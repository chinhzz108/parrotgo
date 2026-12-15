"""Offline address evaluation runner (mock providers by default).

    python -m eval.address.evaluate --cases eval/address/cases.example.jsonl --out .tmp/eval/address-baseline
    python -m eval.address.evaluate --cases ... --out ... --stage graph     # utterance -> mock NLU -> resolver

Live Vietmap requires BOTH --live and PARROTGO_EVAL_ALLOW_LIVE=1 plus VIETMAP_API_KEY;
it is a paid API and stays off unless the owner approves a run.

The evaluator observes the production resolver without changing it: provider and
catalog calls are recorded by wrapping the existing singletons in this process only.
No rank score is treated as a probability: "confident" means the resolver returned
an extracted address (tool status SUCCESS) without asking the customer.
"""

import argparse
import hashlib
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unicodedata
from contextlib import contextmanager, nullcontext
from threading import Lock
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[2]
TMP_ROOT = ROOT / ".tmp"
LIVE_LOCK = TMP_ROOT / "address-eval-live.lock"
APPROVAL_LEDGER = TMP_ROOT / "address-eval-approvals.jsonl"
EXPLORATORY_DISCLAIMER = ("EXPLORATORY ONLY: AI-assisted labels, not human-verified ground truth. "
                          "These numbers are NOT real-world address accuracy and must not be reported as such.")


class RequestBudgetExceeded(RuntimeError):
    pass


PROVIDER_FAILURES = {"PROVIDER_AUTH_ERROR", "PROVIDER_RATE_LIMIT", "PROVIDER_TIMEOUT",
                     "PROVIDER_SERVER_ERROR", "NETWORK_ERROR", "PROVIDER_ERROR"}
# Outcomes that are not business results and never enter any accuracy or clarification denominator.
INSUFFICIENT = "INSUFFICIENT_EVIDENCE"   # label/provider evidence cannot settle identity: neither right nor wrong
NOT_SCORED = {"missing_ground_truth", "NOT_EVALUATED", INSUFFICIENT} | PROVIDER_FAILURES
DECISIONS = ("CONFIRM", "CLARIFY", "NOT_FOUND", "OUT_OF_AREA", "HANDOFF", "PROVIDER_ERROR", "NOT_EVALUATED")


def classify_provider_events(events: list[dict[str, Any]]) -> str | None:
    """Map transport evidence to infrastructure status; never infer business outcomes."""
    for event in events:
        status = event.get("status_code")
        if status in (401, 403):
            return "PROVIDER_AUTH_ERROR"
        if status == 429:
            return "PROVIDER_RATE_LIMIT"
        if isinstance(status, int) and 500 <= status <= 599:
            return "PROVIDER_SERVER_ERROR"
        error = str(event.get("status") or event.get("error") or "").lower()
        if "timeout" in error:
            return "PROVIDER_TIMEOUT"
        if error and any(token in error for token in ("network", "connect", "http", "transport")):
            return "NETWORK_ERROR"
    return None


def provider_error_record(case, category: str, events: list[dict[str, Any]]) -> dict[str, Any]:
    return {"case_id": case.case_id, "split": case.split, "address_type": case.address_type,
            "difficulty": case.difficulty, "synthetic": case.synthetic, "outcome": category,
            "decision": "PROVIDER_ERROR", "evaluation_status": "failed", "provider_requests": len(events),
            "provider_events": events, "flags": [],
            "reason": "provider infrastructure failure; business address outcome not evaluated"}


class RequestBudget:
    def __init__(self, maximum: int):
        if maximum < 1:
            raise ValueError("max HTTP requests must be positive")
        self.maximum = maximum
        self.actual = 0
        self._lock = Lock()
        self.events: list[dict[str, Any]] = []

    def reserve(self):
        with self._lock:
            if self.actual >= self.maximum:
                raise RequestBudgetExceeded(
                    f"HTTP request budget exhausted ({self.maximum}); stopping before the next request"
                )
            self.actual += 1

    def record(self, event: dict[str, Any]):
        with self._lock:
            self.events.append(event)


def _query_count(case, verification: bool | None) -> int:
    """Distinct provider queries the resolver may try for this case (pure string work, no provider)."""
    if verification is False:
        return 1
    try:
        from src.services.address_verification import gate_phrase
        from src.services.driver_address import simplify_search_address
    except Exception:  # estimator must still work before src is importable
        return 3
    raw = case.address_phrase or case.transcript or case.utterance
    gate = gate_phrase(raw)
    place_only = " ".join(raw.replace(gate, " ").split()).strip(" ,;") if gate else None
    return len(dict.fromkeys(q for q in (raw.strip(" ,;"), place_only, simplify_search_address(raw)) if q))


def estimate_request_budget(cases: list[Any], *, stage: str = "resolver", verification: bool | None = None) -> dict[str, Any]:
    """Preflight estimate; no provider/cache/network access.

    expected: the normal path, one Autocomplete + one Place per case.
    conservative: the most the resolver code path can issue per role and case: one Autocomplete
    per distinct fallback query (ADDRESS_VERIFICATION_ENABLED tries raw -> without gate -> simplified,
    only after NOT_FOUND) plus one Place. The Vietmap client has no automatic HTTP retry, so the
    retry allowance is 0; a timeout still costs the request that was sent. Graph stage may resolve
    pickup and destination, so it doubles. ``verification=None`` assumes the flag may be on.
    """
    roles = 2 if stage == "graph" else 1
    rows = []
    for case in cases:
        queries = _query_count(case, verification)
        rows.append({"case_id": case.case_id, "minimum": 0, "expected": 2 * roles,
                     "conservative": (queries + 1) * roles, "fallback_queries": queries - 1,
                     "fallback_possible": queries > 1, "retry_budget": 0})
    return {"stage": stage, "cases": len(cases), "verification_assumed": verification,
            "minimum": sum(r["minimum"] for r in rows),
            "expected": sum(r["expected"] for r in rows),
            "conservative": sum(r["conservative"] for r in rows),
            "per_case": rows}


def run_fingerprint(cases_path: str | Path, *, stage: str, split: str, map_mode: str,
                    evaluation_mode: str = "verified") -> dict[str, Any]:
    """What a checkpoint must match before its records may be reused."""
    from src.config import settings
    return {"dataset_sha256": hashlib.sha256(Path(cases_path).read_bytes()).hexdigest(), "stage": stage, "split": split,
            "map_mode": map_mode, "evaluation_mode": evaluation_mode, "address_verification_enabled": bool(settings.ADDRESS_VERIFICATION_ENABLED),
            "name_match_min": settings.ADDRESS_NAME_MATCH_MIN, "ambiguity_margin": settings.ADDRESS_AMBIGUITY_MARGIN}


APPROVAL_FIELDS = ("approval_ref", "approved_by", "provider", "dataset_sha256", "address_verification_enabled",
                   "environment", "max_requests", "run_id")
PROVIDER = "vietmap_v4"
EVAL_ENVIRONMENTS = {"local", "staging"}   # label of the evaluation host; the app itself always runs APP_ENV=local here


def eval_environment() -> str:
    """Declared evaluation environment (PARROTGO_EVAL_ENVIRONMENT). Production is never accepted."""
    env = os.environ.get("PARROTGO_EVAL_ENVIRONMENT", "local").strip().lower()
    if env not in EVAL_ENVIRONMENTS:
        raise ValueError(f"PARROTGO_EVAL_ENVIRONMENT must be one of {sorted(EVAL_ENVIRONMENTS)}; got {env!r}")
    return env   # the only paid provider this runner budgets (Autocomplete V4 + Place V4)


def approval_request(fingerprint: dict[str, Any], *, run_id: str, max_requests: int | None) -> dict[str, Any]:
    """What the owner must approve for one live run; written by --dry-run --plan-live, never self-approved."""
    return {"approval_ref": "", "approved_by": "", "provider": PROVIDER, "dataset_sha256": fingerprint["dataset_sha256"],
            "address_verification_enabled": fingerprint["address_verification_enabled"],
            "environment": eval_environment(), "max_requests": max_requests, "run_id": run_id,
            "stage": fingerprint["stage"], "split": fingerprint["split"],
            "evaluation_mode": fingerprint.get("evaluation_mode", "verified")}


def verify_approval(approval: dict[str, Any] | None, actual: dict[str, Any]) -> list[str]:
    """Every binding must match this run exactly; the ceiling may only be lowered, never raised."""
    if not isinstance(approval, dict):
        return ["live evaluation needs --approval-file with the owner's approval for this exact run"]
    problems = [f"approval is missing {key}" for key in APPROVAL_FIELDS if approval.get(key) in (None, "")]
    if str(approval.get("environment", "")).lower() in {"production", "prod"} or str(actual["environment"]).lower() in {"production", "prod"}:
        problems.append("live evaluation is never approved for production")
    if approval.get("evaluation_mode", "verified") != actual.get("evaluation_mode", "verified"):
        problems.append(f"approval evaluation_mode={approval.get('evaluation_mode', 'verified')!r} does not match this run "
                        f"({actual.get('evaluation_mode', 'verified')!r})")
    for key in ("provider", "dataset_sha256", "address_verification_enabled", "environment", "run_id", "stage", "split"):
        if key in approval and approval.get(key) not in (None, "") and approval[key] != actual[key]:
            problems.append(f"approval {key}={approval[key]!r} does not match this run ({actual[key]!r})")
    ceiling = approval.get("max_requests")
    if isinstance(ceiling, bool) or not isinstance(ceiling, int) or ceiling < 1:
        problems.append("approval max_requests must be a positive integer")
    elif not actual["max_requests"] or actual["max_requests"] > ceiling:
        problems.append(f"--max-requests {actual['max_requests']} exceeds the approved ceiling {ceiling}")
    return problems


def claim_approval(approval: dict[str, Any] | None, actual: dict[str, Any]) -> dict[str, Any]:
    """Check the bindings, then record the approval as used. A used approval or run ID (and its budget) is never reused."""
    problems = verify_approval(approval, actual)
    if problems:
        raise ValueError("; ".join(problems))
    APPROVAL_LEDGER.parent.mkdir(parents=True, exist_ok=True)
    used = [json.loads(l) for l in APPROVAL_LEDGER.read_text(encoding="utf-8").splitlines() if l.strip()] \
        if APPROVAL_LEDGER.exists() else []
    if any(entry.get("approval_ref") == approval["approval_ref"] for entry in used):
        raise ValueError(f"approval {approval['approval_ref']!r} was already used; a new live run needs a new approval")
    if any(entry.get("run_id") == actual["run_id"] for entry in used):
        raise ValueError(f"run_id {actual['run_id']!r} already had a live run; use a new output directory and approval")
    entry = {**{k: approval.get(k) for k in APPROVAL_FIELDS}, "granted_max_requests": approval["max_requests"],
             "max_requests": actual["max_requests"], "claimed_at": time.strftime("%Y-%m-%dT%H:%M:%S%z")}
    with APPROVAL_LEDGER.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry


@contextmanager
def live_job_lock():
    LIVE_LOCK.parent.mkdir(parents=True, exist_ok=True)
    try:
        fd = os.open(LIVE_LOCK, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError as exc:
        raise ValueError("another live address evaluation is already running") from exc
    try:
        os.write(fd, str(os.getpid()).encode())
        yield
    finally:
        os.close(fd)
        LIVE_LOCK.unlink(missing_ok=True)

# ---------------------------------------------------------------- environment guards


def output_dir(path: str | Path) -> Path:
    """Evaluation artefacts (and the graph-stage SQLite DB) only ever live under .tmp/."""
    out = Path(path).resolve()
    if not out.is_relative_to(TMP_ROOT.resolve()):
        raise ValueError(f"Evaluation output must be under {TMP_ROOT}; refusing {out}")
    out.mkdir(parents=True, exist_ok=True)
    return out


def configure_environment(out: Path, *, live: bool, max_requests: int | None = None) -> dict[str, str]:
    """Must run before src is imported. Returns the effective mode summary."""
    if live:
        if os.environ.get("PARROTGO_EVAL_ALLOW_LIVE") != "1" or not os.environ.get("VIETMAP_API_KEY") or not max_requests:
            raise ValueError("Live evaluation needs --live, PARROTGO_EVAL_ALLOW_LIVE=1, VIETMAP_API_KEY and --max-requests (paid API)")
    os.environ.update({
        "PARROTGO_DISABLE_DOTENV": "1", "LLM_MODE": "mock", "RAG_ENABLED": "false",
        "MAP_MODE": "live" if live else "mock", "DASHBOARD_ENABLED": "false", "CUSTOMER_AUTH_ENABLED": "false",
        "APP_ENV": "local", "PERSISTENT_DB_PATH": str(out / "eval.sqlite3"),
        "ADMISSION_DB_PATH": str(out / "admission.sqlite3"), "GEO_DATA_PATH": str(out / "snapshot_places.json"),
    })
    snapshot = ROOT / "data" / "snapshot_places.json"
    if snapshot.exists() and not (out / "snapshot_places.json").exists():
        shutil.copyfile(snapshot, out / "snapshot_places.json")  # read-only copy; repo data untouched
    return {"map_mode": os.environ["MAP_MODE"], "llm_mode": "mock", "rag": "disabled"}


def assert_safe_settings(out: Path) -> None:
    from src.config import settings
    db = Path(settings.PERSISTENT_DB_PATH).resolve()
    if not db.is_relative_to(TMP_ROOT.resolve()):
        raise ValueError(f"Refusing to evaluate with a non-temporary booking DB: {db}")


# ---------------------------------------------------------------- observation


def _norm(text: Any) -> str:
    text = unicodedata.normalize("NFD", str(text or "").lower()).replace("đ", "d")
    return " ".join("".join(ch for ch in text if unicodedata.category(ch) != "Mn").split())


def _category(item: dict[str, Any]) -> str | None:
    categories = item.get("categories")
    first = categories[0] if isinstance(categories, list) and categories else None
    return item.get("category") or first


def candidate_view(item: dict[str, Any], source: str) -> dict[str, Any]:
    comp = item.get("components") or {}
    return {"place_id": item.get("place_id") or item.get("ref_id"), "name": item.get("name") or item.get("address_name"),
            "formatted": item.get("formatted"), "coords": item.get("coords"),
            "category": _category(item),
            "house_number": comp.get("house_number"), "ward": comp.get("ward"), "gate_id": item.get("gate_id"), "source": source}


class ProviderSpy:
    """Records catalog and provider candidates in call order for one case."""

    def __init__(self):
        from src.db.in_memory_cache import geo_cache
        from src.services.maps.client import vietmap_client
        self.client, self.cache = vietmap_client, geo_cache
        self.calls: list[dict[str, Any]] = []

    def __enter__(self):
        resolve, lookup = self.client.resolve_address, self.cache.lookup_address

        def spy_resolve(raw_address, *args, **kwargs):
            result = resolve(raw_address, *args, **kwargs)
            items = list(result.get("candidates") or [])
            if result.get("tool_status") == "SUCCESS" or (result.get("formatted") and not items):
                items = [result] + items
            selected = (kwargs.get("metadata") or {}).get("selected_candidate")
            self.calls.append({"source": "provider", "query": raw_address, "status": result.get("tool_status"),
                               "selection": bool(selected), "candidates": [candidate_view(i, "provider") for i in items]})
            return result

        def spy_lookup(raw_phrase):
            places = lookup(raw_phrase)
            from src.services.map_resolver import _local_candidate
            self.calls.append({"source": "catalog", "query": raw_phrase, "status": "HIT" if places else "MISS",
                               "candidates": [candidate_view(_local_candidate(p), "catalog") for p in places]})
            return places

        self.client.resolve_address, self.cache.lookup_address = spy_resolve, spy_lookup
        return self

    def __exit__(self, *exc):
        del self.client.resolve_address  # restore the class method
        del self.cache.lookup_address
        return False

    def retrieved(self) -> list[dict[str, Any]]:
        """Distinct candidates in the order sources produced them (selection re-reads excluded)."""
        seen, ordered = set(), []
        for call in self.calls:
            if call.get("selection"):
                continue
            for cand in call["candidates"]:
                key = cand["place_id"] or (_norm(cand["formatted"]), json.dumps(cand["coords"], sort_keys=True))
                if key not in seen:
                    seen.add(key)
                    ordered.append(cand)
        return ordered

    def provider_queries(self) -> list[str]:
        return [c["query"] for c in self.calls if c["source"] == "provider"]


def observe_resolver(case) -> dict[str, Any]:
    from src.core.state import get_initial_booking_slots
    from src.services.map_resolver import resolve_address_update
    query = case.address_phrase or case.transcript or case.utterance  # gold extraction isolates the resolver
    with ProviderSpy() as spy:
        result = resolve_address_update(update={"slot_name": case.role, "value": query, "metadata": {}},
                                        target=case.role, session_city=None,
                                        existing_slots=get_initial_booking_slots(), crm_profile=None)
    return {"stage": "resolver", "extracted_query": query, "slot": result["slot"], "tool_status": result["tool_status"],
            "retrieved": spy.retrieved(), "provider_queries": spy.provider_queries()}


def observe_graph(case, out: Path) -> dict[str, Any]:
    from src.cli.runner import SessionRunner
    runner = SessionRunner(phone="0000000000", name="Eval", db_path=str(out / "eval.sqlite3"))
    runner.start_new_session()
    with ProviderSpy() as spy:
        runner.handle_turn(case.transcript or case.utterance)
    state = runner.voice_snapshot()
    slot = (state.get("booking_slots") or {}).get(case.role) or {}
    extracted = [u.get("value") for u in state.get("turn_extracted_slots") or [] if u.get("slot_name") == case.role]
    return {"stage": "graph", "extracted_query": extracted[0] if extracted else None, "slot": slot,
            "tool_status": state.get("tool_status"), "retrieved": spy.retrieved(), "provider_queries": spy.provider_queries()}


# ---------------------------------------------------------------- scoring


def haversine_m(a: dict, b: dict) -> float:
    lat1, lng1, lat2, lng2 = map(math.radians, (a["lat"], a["lng"], b["lat"], b["lng"]))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lng2 - lng1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def matches(candidate: dict[str, Any] | None, expected: dict[str, Any]) -> bool:
    """Same place: listed provider/catalog ID, or within tolerance of the labeled point (any provider ID)."""
    if not candidate:
        return False
    if candidate.get("place_id") and candidate["place_id"] in set(expected.get("place_ids") or []):
        return True
    if candidate.get("coords"):
        points = [p for p in [expected.get("coords"), *(expected.get("alt_coords") or [])] if p]  # several valid places
        return any(haversine_m(candidate["coords"], p) <= float(expected.get("tolerance_m", 150)) for p in points)
    return False


def readback_has_name(view: dict[str, Any], expected: dict[str, Any]) -> bool | None:
    """Does the address the bot reads back/stores still carry the place name the customer asked for?"""
    tokens = [_norm(t) for t in expected.get("name_tokens") or []]
    if not tokens:
        return None
    text = _norm(f"{view.get('name') or ''} {view.get('formatted') or ''}")
    return all(t in text for t in tokens)


def _house_number(view: dict[str, Any]) -> str | None:
    if view.get("house_number"):
        return str(view["house_number"])
    m = re.match(r"\s*(?:số\s+)?(\d+[a-zA-Z]?(?:/\d+)*)\b", str(view.get("name") or view.get("formatted") or ""))
    return m.group(1) if m else None


# ---------------------------------------------------------------- PR-06N: decision & resolution evidence

_ALLEY_RE = re.compile(r"(?<!\w)(ngõ|ngo|ngách|ngach|hẻm|hem|kiệt|kiet)\s+(\d+[a-zA-Z]?(?:/\d+)*)", re.I)
_STREET_RE = re.compile(r"(?<!\w)(?:đường|duong|phố|pho)\s+([^,]+)", re.I)
_LEAD_NUMBER = re.compile(r"^\s*(?:số\s+(?:nhà\s+)?)?(\d+[a-zA-Z]?(?:/\d+[a-zA-Z]?)*(?:-\d+)?)\b", re.I)
_STOP = {"so", "nha", "duong", "pho", "ngo", "ngach", "hem", "kiet", "phuong", "xa", "quan", "huyen", "tinh", "thanh",
         "tp", "toa", "tang", "cong", "sanh", "o", "tai", "don", "toi", "di", "den"}


def _spoken(case) -> str:
    return case.address_phrase or case.transcript or case.utterance or ""


def _alley_pairs(text: Any) -> set[tuple[str, str]]:
    level = {"ngo": "ngo", "ngach": "ngach", "hem": "hem", "kiet": "hem"}
    return {(level[_norm(a)], n.lower()) for a, n in _ALLEY_RE.findall(str(text or ""))}


def _lead_number(text: Any) -> str | None:
    m = _LEAD_NUMBER.match(str(text or ""))
    return m.group(1).lower() if m else None


def _name_tokens(text: Any) -> list[str]:
    return [t for t in _norm(text).split() if t not in _STOP and not t[0].isdigit()]


def _contained_other_place(requested: str, name: str, location: str = "") -> bool:
    """Name carries every requested word but adds a different name in front ("Pedro Vincom…", "Nhà thuốc BV…")
    or between them ("Lotte Mart … Center"): a place inside/next to the requested one, not the same place."""
    want = list(dict.fromkeys(_name_tokens(requested)))
    loc = set(_norm(location).split())
    got = [t for t in _name_tokens(name) if t in want or t not in loc]
    if not want or not set(want) <= set(got):
        return False
    first, last = min(got.index(t) for t in want), max(got.index(t) for t in want)
    descriptors = {"quoc", "te", "trung", "uong", "da", "khoa", "quan", "doi", "nhan", "dan", "hanh", "khach"}
    return any(t not in want for t in got[:first]) or any(t not in want and t not in descriptors for t in got[first:last])


def _after_name(formatted: Any) -> str:
    """Address part after the first comma: location words, not part of the place name."""
    text = str(formatted or "")
    return text.split(",", 1)[1] if "," in text else ""


def _provider_view(selected: dict[str, Any] | None, retrieved: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The provider's own candidate behind a selection (the slot's readback may contain the customer's words)."""
    if not selected:
        return None
    pid = selected.get("place_id")
    return next((c for c in retrieved if pid and c.get("place_id") == pid), None) or selected


def _requested_place(case) -> str:
    return re.split(r"(?:,\s*|\s+)(?:phường|xã|quận|huyện|tỉnh|thành phố)\s+|,", _spoken(case), maxsplit=1, flags=re.I)[0]


def entity_match(case, view: dict[str, Any] | None) -> bool | None:
    """Same place as labeled? Independent identity evidence only: a labeled provider id, or the labeled
    name(s) found in the provider's own name without a different place name around them. Coordinates never count."""
    if not view:
        return None
    exp = case.expected
    if view.get("place_id") and view["place_id"] in set(exp.get("place_ids") or []):
        return True
    names = list(exp.get("entity_names") or [])
    if exp.get("name_tokens"):
        names.append(" ".join(exp["name_tokens"]))
    if not names:
        return None   # a different provider id is not proof of a different place, and coordinates are not identity
    text = _norm(f"{view.get('name') or ''} {str(view.get('formatted') or '').split(',')[0]}")
    for label in names:
        parts = [_norm(t) for t in (exp.get("name_tokens") or [label])] if label == " ".join(exp.get("name_tokens") or []) else [_norm(label)]
        if all(p and p in text for p in parts) and not _contained_other_place(label, view.get("name") or "", _after_name(view.get("formatted"))):
            return True
    return False


def resolution_checks(case, view: dict[str, Any] | None, slot: dict[str, Any]) -> dict[str, Any]:
    """Checks that apply to this case; None = not applicable or no evidence. Uses the provider candidate only."""
    exp, spoken = case.expected, _spoken(case)
    name = f"{(view or {}).get('name') or ''}"
    first_segment = f"{name} {str((view or {}).get('formatted') or '').split(',')[0]}"
    checks: dict[str, Any] = {"coordinate_match": None, "entity_match": entity_match(case, view), "house_number_match": None,
                              "street_match": None, "alley_structure_match": None, "entrance_match": None, "category_match": None}
    if exp.get("coords") or exp.get("place_ids"):
        checks["coordinate_match"] = matches(view, exp)
    wanted_house = str(exp.get("house_number") or "").lower() or _lead_number(_requested_place(case))
    if wanted_house:
        got = str((view or {}).get("house_number") or "").lower() or _lead_number(name)
        checks["house_number_match"] = bool(got) and got == wanted_house   # missing on the provider side is not a match
    alleys = _alley_pairs(spoken)
    if alleys:
        checks["alley_structure_match"] = alleys <= _alley_pairs(first_segment)
    street = _STREET_RE.search(_requested_place(case))
    if street:
        # Street against street: the candidate's own "Đường/Phố X" (or its street component), never its whole name.
        cand = _STREET_RE.search(name)
        cand_street = cand.group(1) if cand else ((view or {}).get("components") or {}).get("street")
        want, have = set(_name_tokens(street.group(1))), set(_name_tokens(cand_street))
        checks["street_match"] = (bool(want & have) if want and have else None)
    if exp.get("category") and (view or {}).get("category"):
        checks["category_match"] = _norm(view["category"]) == _norm(exp["category"])
    ent = exp.get("entrance") or {}
    if ent.get("gate_id") and slot.get("gate_id"):
        checks["entrance_match"] = slot["gate_id"] == ent["gate_id"]
    checks["insufficient_evidence"] = checks["entity_match"] is None
    return checks


def invalid_options(case, presented: list[dict[str, Any]]) -> list[str]:
    """Clarification options that cannot be what the customer said: street house numbers offered for alley
    numbers, or places inside/next to the one the customer named."""
    spoken, requested = _spoken(case), _requested_place(case)
    alleys = _alley_pairs(spoken)
    alley_numbers = {n for _, n in alleys}
    spoken_house = _lead_number(requested)
    bad = []
    for option in presented:
        name = option.get("name") or str(option.get("formatted") or "").split(",")[0]
        number = _lead_number(name)
        if alleys and not spoken_house and number in alley_numbers and not _alley_pairs(name):
            bad.append(name)
        elif _contained_other_place(requested, name, _after_name(option.get("formatted"))):
            bad.append(name)
    return bad


def decision_of(slot: dict[str, Any], tool_status: str | None) -> str:
    status, kind = slot.get("status"), slot.get("clarification_kind")
    if status in {"extracted", "confirmed"} or (kind == "confirm_place" and slot.get("formatted")):
        return "CONFIRM"
    if kind == "out_of_area":
        return "OUT_OF_AREA"
    if kind == "not_found" or tool_status == "NOT_FOUND":
        return "NOT_FOUND"
    if kind == "support_choice":
        return "HANDOFF"
    return "CLARIFY"


def score_case(case, obs: dict[str, Any], exploratory: bool = False) -> dict[str, Any]:
    slot = obs["slot"] or {}
    status = slot.get("status")
    kind = slot.get("clarification_kind")
    resolved = status in {"extracted", "confirmed"}
    proposing = status == "needs_clarification" and kind == "confirm_place" and bool(slot.get("formatted"))
    selected = candidate_view(slot, "selected") if resolved or proposing else None
    presented = [candidate_view(c, "presented") for c in slot.get("candidates") or []]
    retrieved = obs["retrieved"]
    record = {"case_id": case.case_id, "split": case.split, "address_type": case.address_type, "difficulty": case.difficulty,
              "synthetic": case.synthetic, "stage": obs["stage"], "expected_outcome": case.expected_outcome,
              "bot_status": status, "clarification_kind": kind, "tool_status": obs["tool_status"],
              "extracted_query": obs["extracted_query"], "provider_queries": obs["provider_queries"],
              "retrieved": retrieved[:5], "selected": selected, "presented": presented[:5], "flags": []}
    record["decision"] = decision_of(slot, obs["tool_status"])
    if obs["stage"] == "graph" and case.address_phrase:
        if not obs["extracted_query"]:
            record["flags"].append("query_extraction_miss")
        elif _norm(case.address_phrase) not in _norm(obs["extracted_query"]):
            record["flags"].append("query_extraction_mismatch")
    if not (case.has_ground_truth or (exploratory and case.has_exploratory_label)):
        record["outcome"] = "missing_ground_truth"
        return record
    if obs["stage"] == "graph" and status in {None, "empty"}:
        record["outcome"] = "query_extraction_miss"  # NLU never filled this role; resolver was not reached for it
        return record
    exp = case.expected
    rank = next((i + 1 for i, c in enumerate(retrieved) if matches(c, exp)), None)
    record["expected_rank"] = rank
    presented_rank = next((i + 1 for i, c in enumerate(presented) if matches(c, exp)), None)
    record["presented_rank"] = presented_rank

    if case.address_type in {"admin_old", "admin_new"} and exp.get("admin_units") and not (exp.get("place_ids") or exp.get("coords")):
        record["admin_only"] = True  # scored against legal successor units, excluded from POI metrics
        ward = _norm((selected or {}).get("ward") or "")
        units = {_norm(u) for u in exp["admin_units"]}
        if not resolved:
            record["outcome"] = "correct_clarification" if case.expected_outcome == "clarify" else "admin_unit_unresolved"
        else:
            record["outcome"] = "admin_unit_correct" if any(u and u in ward for u in units) else "false_confident_match"
        return record

    view = _provider_view(selected, retrieved)
    checks = resolution_checks(case, view, slot) if selected else None
    record["resolution"] = checks
    failed = [k for k in ("entity_match", "house_number_match", "street_match", "alley_structure_match", "entrance_match")
              if checks and checks[k] is False]
    record["invalid_options"] = invalid_options(case, presented) if not resolved else []

    if proposing and case.expected_outcome in {"resolve", "clarify"}:
        # One candidate read back for a yes/no: an extra turn, not a disambiguation question.
        record["outcome"] = "confirmation_requested" if matches(selected, exp) and not failed or case.expected_outcome == "clarify" and not exp else "wrong_candidate_proposed"
    elif case.expected_outcome == "resolve":
        if resolved and matches(selected, exp) and failed:
            # Near the labeled point is not the labeled place/house/alley (PR-06N): a confident wrong answer.
            record["outcome"] = "false_confident_match"
            record["flags"] += [f"{k.removesuffix('_match')}_mismatch" for k in failed]
        elif resolved and matches(selected, exp) and checks and checks["insufficient_evidence"]:
            record["outcome"] = INSUFFICIENT
        elif resolved and matches(selected, exp):
            record["outcome"] = "correct_resolution"
        elif resolved:
            record["outcome"] = "false_confident_match"
            if rank and rank > 1:
                record["flags"].append("ranking_error")
            elif not rank:
                # A provider-returned candidate that was selected but is the
                # wrong entity is a verification/ranking failure.  Absence of
                # the expected candidate cannot be inferred from that decision.
                record["flags"].append("wrong_candidate_proposed")
        elif rank is None:
            record["outcome"] = "retrieval_miss"
        elif kind in {"out_of_area", "not_found"}:
            record["outcome"] = "wrong_rejection"
        elif rank == 1 and len(retrieved) == 1:
            record["outcome"] = "unnecessary_clarification"
        elif presented_rank or rank:
            record["outcome"] = "ranking_error" if (presented_rank or rank) > 1 else "unnecessary_clarification"
    elif case.expected_outcome == "clarify":
        if resolved:
            record["outcome"] = "false_confident_match" if not matches(selected, exp) else "skipped_required_clarification"
        elif record["decision"] == "OUT_OF_AREA":
            record["outcome"] = "wrong_rejection"           # refusing service is not asking the customer
        elif record["invalid_options"]:
            record["outcome"] = "clarification_with_invalid_options"
        elif record["decision"] == "NOT_FOUND":
            # A generic provider NOT_FOUND is a rejection, not evidence that
            # the bot asked an appropriate clarification question.
            record["outcome"] = "wrong_rejection"
        else:
            record["outcome"] = "correct_clarification"
    else:  # reject_out_of_area / not_found / handoff
        record["outcome"] = "false_confident_match" if resolved else "correct_rejection"
        if resolved and failed:
            record["flags"] += [f"{k.removesuffix('_match')}_mismatch" for k in failed]

    if selected:
        record["readback_name_match"] = readback_has_name(selected, exp)
    if resolved and selected:
        if exp.get("house_number"):
            # Provider evidence only: a readback built from the customer's words proves nothing.
            record["house_number_match"] = checks["house_number_match"]
        if exp.get("category"):
            record["category_match"] = checks["category_match"]
        if exp.get("entrance"):
            ent = exp["entrance"]
            if ent.get("gate_id") and slot.get("gate_id"):
                record["entrance_match"] = slot["gate_id"] == ent["gate_id"]
            else:
                record["entrance_match"] = None  # resolver exposes no comparable entrance
    hn = exp.get("house_number")
    spoken = " ".join(t for t in (case.address_phrase, case.transcript, case.utterance) if t)
    if hn and re.search(rf"(?<!\d){re.escape(str(hn))}(?!\d)", spoken) and obs["provider_queries"] and \
            not any(re.search(rf"(?<!\d){re.escape(str(hn))}(?!\d)", q) for q in obs["provider_queries"]):
        record["flags"].append("query_dropped_house_number")
    # e2e (simulated): resolved correctly, or the correct place was offered and a cooperative customer picks it
    record["e2e_verified_simulated"] = record["outcome"] in {"correct_resolution", "correct_rejection", "admin_unit_correct", "confirmation_requested"} or bool(
        case.expected_outcome == "resolve" and not resolved and presented_rank)
    return record


def rescore_record(case, old: dict[str, Any]) -> dict[str, Any]:
    """Re-score a stored results.jsonl record with the current rules, without touching the artifact.

    Rebuilds the observation from what the record kept (bot status, kind, selected/presented/retrieved
    candidate views, provider events). Fields a record never stored stay unknown.
    """
    events = old.get("provider_events") or []
    failure = classify_provider_events(events)
    if failure:
        return {**provider_error_record(case, failure, events), "previous_outcome": old.get("outcome")}
    if old.get("outcome") == "NOT_EVALUATED":
        return {**old, "decision": "NOT_EVALUATED", "previous_outcome": "NOT_EVALUATED"}
    selected = old.get("selected") or {}
    slot = {"status": old.get("bot_status"), "clarification_kind": old.get("clarification_kind"),
            "candidates": [dict(c) for c in old.get("presented") or []]}
    if selected:
        slot.update(name=selected.get("name"), formatted=selected.get("formatted"), coords=selected.get("coords"),
                    place_id=selected.get("place_id"), gate_id=selected.get("gate_id"),
                    components={"house_number": selected.get("house_number"), "ward": selected.get("ward")})
    obs = {"stage": old.get("stage") or "resolver", "extracted_query": old.get("extracted_query"), "slot": slot,
           "tool_status": old.get("tool_status"), "retrieved": old.get("retrieved") or [],
           "provider_queries": old.get("provider_queries") or []}
    record = score_case(case, obs, exploratory=True)
    record.update(previous_outcome=old.get("outcome"), provider_requests=old.get("provider_requests"))
    return record


def not_evaluated_record(case, reason: str, events: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    """Interrupted or never-started case. Requests it already spent stay attributed to it."""
    events = list(events or [])
    sent = [e for e in events if "status_code" in e or e.get("status") not in {"RequestBudgetExceeded"}]
    return {"case_id": case.case_id, "split": case.split, "address_type": case.address_type,
            "difficulty": case.difficulty, "synthetic": case.synthetic,
            "outcome": "NOT_EVALUATED", "decision": "NOT_EVALUATED",
            "evaluation_status": "partial" if events else "not_started",
            "reason": reason, "flags": [], "provider_requests": len(sent),
            "provider_events": events}


TOP1_OK = {"correct_resolution", "confirmation_requested"}
# Coverage groups (same names as eval/address/ground_truth.py ADDRESS_GROUPS).
GROUPS = {"poi": {"poi"}, "house_number": {"house_number", "alley"}, "entrance": {"mega_poi_gate"},
          "admin_old": {"admin_old"}, "duplicate_name": {"chain_branch"}, "landmark": {"landmark"}, "street": {"street"}}


def _ratio(num: int, den: int) -> dict[str, Any]:
    return {"value": round(num / den, 4) if den else None, "numerator": num, "denominator": den}


def compute_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    gt = [r for r in records if r.get("outcome") not in NOT_SCORED]
    resolve = [r for r in gt if r["expected_outcome"] == "resolve" and not r.get("admin_only")]
    confident = [r for r in gt if r["bot_status"] in {"extracted", "confirmed"}]
    retrievable_top1 = [r for r in resolve if r.get("expected_rank") == 1]
    outcomes: dict[str, int] = {}
    for r in records:
        outcomes[r["outcome"]] = outcomes.get(r["outcome"], 0) + 1

    def rate(key):
        evaluable = [r for r in gt if r.get(key) is not None]
        return {**_ratio(sum(1 for r in evaluable if r[key] is False), len(evaluable)),
                "not_evaluable": sum(1 for r in gt if key not in r or r.get(key) is None)}
    infra = [r for r in records if r.get("outcome") in PROVIDER_FAILURES]
    attempted = [r for r in records if r.get("outcome") not in {"NOT_EVALUATED", "missing_ground_truth"}]
    return {
        "cases": len(records), "with_ground_truth": len(gt),
        "missing_ground_truth": outcomes.get("missing_ground_truth", 0),
        "source_recall_at_1": _ratio(sum(1 for r in resolve if r.get("expected_rank") == 1), len(resolve)),
        "source_recall_at_5": _ratio(sum(1 for r in resolve if r.get("expected_rank") and r["expected_rank"] <= 5), len(resolve)),
        "ranking_top1_accuracy": _ratio(sum(1 for r in resolve if r["outcome"] in TOP1_OK or r.get("presented_rank") == 1), len(resolve)),
        "ranking_top5_accuracy": _ratio(sum(1 for r in resolve if r["outcome"] in TOP1_OK or (r.get("presented_rank") or 99) <= 5), len(resolve)),
        "poi_category_mismatch_rate": rate("category_match"),
        "house_number_mismatch_rate": rate("house_number_match"),
        "entrance_mismatch_rate": rate("entrance_match"),
        "false_confident_match_rate": _ratio(sum(1 for r in confident if r["outcome"] == "false_confident_match"), len(confident)),
        "unnecessary_clarification_rate": _ratio(sum(1 for r in retrievable_top1 if r["outcome"] == "unnecessary_clarification"), len(retrievable_top1)),
        "single_candidate_confirmation_rate": _ratio(sum(1 for r in resolve if r["outcome"] == "confirmation_requested"), len(resolve)),
        "readback_missing_place_name_rate": rate("readback_name_match"),
        "e2e_verified_address_accuracy_simulated": _ratio(sum(1 for r in gt if r.get("e2e_verified_simulated")), len(gt)),
        "query_dropped_house_number": sum(1 for r in records if "query_dropped_house_number" in r["flags"]),
        "query_extraction_errors": sum(1 for r in records if {"query_extraction_miss", "query_extraction_mismatch"} & set(r["flags"])),
        "outcomes": outcomes,
        "infrastructure_failures": {name: sum(r.get("outcome") == name for r in infra) for name in sorted(PROVIDER_FAILURES)},
        "infrastructure_failure_rate": _ratio(len(infra), len(attempted)),
        "evaluated_cases": len([r for r in records if r.get("evaluation_status") == "complete"]),
        "insufficient_evidence": outcomes.get(INSUFFICIENT, 0),
        "decision_outcomes": {d: n for d in DECISIONS if (n := sum(1 for r in records if r.get("decision") == d))},
        "clarification_with_invalid_options": outcomes.get("clarification_with_invalid_options", 0),
        "resolution_mismatches": {k: sum(1 for r in records if f"{k}_mismatch" in r.get("flags", []))
                                  for k in ("entity", "house_number", "street", "alley_structure", "entrance")},
    }


def clarify_report(records: list[dict[str, Any]]) -> dict[str, Any]:
    """CLARIFY reported on its own: asking is right for these cases, so they never enter resolve accuracy."""
    gt = [r for r in records if r.get("outcome") not in NOT_SCORED]
    expected = [r for r in gt if r.get("expected_outcome") == "clarify"]
    asked = [r for r in gt if r.get("bot_status") not in {"extracted", "confirmed"}]
    return {"expected_clarify": len(expected),
            "correct_clarification": _ratio(sum(1 for r in expected if r["outcome"] == "correct_clarification"), len(expected)),
            "skipped_required_clarification": sum(1 for r in expected if r["outcome"] in {"false_confident_match", "skipped_required_clarification"}),
            "bot_asked": len(asked),
            "clarification_with_invalid_options": sum(1 for r in expected if r["outcome"] == "clarification_with_invalid_options"),
            "out_of_area_instead_of_question": sum(1 for r in expected if r["outcome"] == "wrong_rejection"),
            "unnecessary_clarification": sum(1 for r in gt if r["outcome"] == "unnecessary_clarification")}


def exploratory_scope(records: list[dict[str, Any]]) -> dict[str, Any]:
    """Which exploratory numbers mean anything (PR-06G policy).

    connectivity: provider HTTP status/latency only (meta.live_guard), never accuracy.
    expected_action: CLARIFY/NOT_FOUND/HANDOFF outcomes, and whether a CONFIRM case was resolved at all.
    location: place-identity metrics, only from CONFIRM cases whose label carries coordinates/place_id.
    """
    scored = [r for r in records if r.get("outcome") not in NOT_SCORED]
    location = [r for r in scored if r.get("expected_outcome") == "resolve" and "expected_rank" in r]
    return {"connectivity": "meta.live_guard.request_events (status/latency only; not accuracy)",
            "expected_action_cases": len(scored),
            "expected_action_outcomes": {o: sum(r["outcome"] == o for r in scored) for o in sorted({r["outcome"] for r in scored})},
            "location_cases": [r["case_id"] for r in location],
            "location_note": "place-identity metrics (recall/top-1/house number) use only location_cases"}


def group_metrics(records: list[dict[str, Any]]) -> dict[str, Any]:
    return {name: compute_metrics([r for r in records if r.get("address_type") in types]) for name, types in GROUPS.items()}


# ---------------------------------------------------------------- run


def _git() -> dict[str, Any]:
    def run(*args):
        try:
            # Never hand provider credentials to child processes.
            env = {k: v for k, v in os.environ.items() if k != "VIETMAP_API_KEY"}
            return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, check=True, env=env).stdout.strip()
        except (OSError, subprocess.CalledProcessError):
            return None
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def evaluate(cases_path: str | Path, out: str | Path, *, stage: str = "resolver", split: str = "all", live: bool = False,
             configure: bool = True, max_requests: int | None = None, resume: bool = False,
             dry_run: bool = False, approval: dict[str, Any] | None = None, plan_live: bool = False,
             exploratory: bool = False) -> dict[str, Any]:
    out = output_dir(out)
    if live and not max_requests:
        raise ValueError("live evaluation requires an explicit positive max_requests")
    mode = configure_environment(out, live=live, max_requests=max_requests) if configure else {"map_mode": os.environ.get("MAP_MODE", "mock"), "llm_mode": os.environ.get("LLM_MODE", "mock")}
    from eval.address.schema import EXPLORATORY_LABELS, SCHEMA_VERSION, load_cases
    cases, errors = load_cases(cases_path)
    if split != "all":
        cases = [c for c in cases if c.split == split]
    if exploratory:
        # Kept apart from verified evaluation: AI-assisted labels only, clearly named output, loud disclaimer.
        if "exploratory" not in out.name:
            raise ValueError("exploratory output directory name must contain 'exploratory'")
        mixed = sorted({c.label_status for c in cases} - EXPLORATORY_LABELS)
        if mixed:
            raise ValueError(f"exploratory runs take ai_assisted cases only; found {mixed}. Keep verified datasets separate")
    from src.config import settings
    # plan_live: a network-free dry run that checks a checkpoint from a live run (fingerprint says "live").
    evaluation_mode = "exploratory" if exploratory else "verified"
    fingerprint = run_fingerprint(cases_path, stage=stage, split=split, map_mode="live" if live or plan_live else mode["map_mode"],
                                  evaluation_mode=evaluation_mode)
    checkpoint_path = out / "checkpoint.json"
    prior_records, resume_check = [], None
    if resume and checkpoint_path.exists():
        checkpoint = json.loads(checkpoint_path.read_text(encoding="utf-8"))
        saved = checkpoint.get("fingerprint")
        if checkpoint.get("records") and saved != fingerprint:
            # Records from another dataset/provider/config must never be mixed into this run.
            raise ValueError(f"checkpoint does not match this run (saved {saved}, now {fingerprint}); use a new --out")
        prior_records = checkpoint.get("records") or []
    completed_ids = {r.get("case_id") for r in prior_records if r.get("evaluation_status", "complete") == "complete"}
    todo = [c for c in cases if c.case_id not in completed_ids]
    estimate = estimate_request_budget(todo, stage=stage, verification=bool(settings.ADDRESS_VERIFICATION_ENABLED))
    if plan_live and not dry_run:
        raise ValueError("--plan-live is only for --dry-run")
    if dry_run:
        if live:
            raise ValueError("dry-run cannot be combined with --live")
        preflight = {"status": "dry_run", "fingerprint": fingerprint, "resume": resume,
                     "completed_reused": sorted(completed_ids), "to_run": [c.case_id for c in todo], "estimate": estimate}
        (out / "preflight.json").write_text(json.dumps(preflight, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if plan_live:
            request = approval_request(fingerprint, run_id=out.name, max_requests=max_requests or estimate["conservative"])
            (out / "approval_request.json").write_text(json.dumps(request, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if not checkpoint_path.exists():  # never overwrite a real checkpoint with a dry run
            checkpoint_path.write_text(json.dumps({"status": "dry_run", "fingerprint": fingerprint, "records": [],
                                                   "estimate": estimate}, indent=2) + "\n", encoding="utf-8")
        return {"meta": {"dry_run": True, "estimate": estimate, "preflight": preflight}, "overall": {"cases": 0}}
    assert_safe_settings(out)
    if live:
        bound = approval_request(fingerprint, run_id=out.name, max_requests=max_requests)
        approval = claim_approval(approval, bound)  # before any provider import or request
    else:
        approval = None
    if stage == "resolver":
        from src.db.in_memory_cache import geo_cache
        snapshot = out / "snapshot_places.json"
        if snapshot.exists():
            geo_cache.hydrate_snapshot(snapshot)
    from src.services import vietmap_v4
    budget = RequestBudget(max_requests) if live else None
    previous_budget = getattr(vietmap_v4, "_EVAL_REQUEST_BUDGET", None)
    vietmap_v4._EVAL_REQUEST_BUDGET = budget
    records = [r for r in prior_records if r.get("case_id") in completed_ids]
    stop_events: list[dict[str, Any]] = []
    stop_case = None
    try:
        stop_reason = None
        lock = live_job_lock() if live else nullcontext()
        with lock:
            for case in cases:
                if case.case_id in completed_ids:
                    continue
                start_event = len(budget.events) if budget else 0
                try:
                    try:
                        obs = observe_graph(case, out) if stage == "graph" else observe_resolver(case)
                    except TimeoutError:
                        case_events = budget.events[start_event:] if budget else []
                        record = provider_error_record(case, "PROVIDER_TIMEOUT", case_events)
                        record.update({"evaluation_mode": evaluation_mode})
                        records.append(record)
                        continue
                    case_events = budget.events[start_event:] if budget else []
                    # Resolver-reported API_ERROR without HTTP evidence (mock, or a failure before any event) is still
                    # an infrastructure failure, never a correct clarification/rejection.
                    provider_failure = classify_provider_events(case_events) or (
                        "PROVIDER_ERROR" if obs.get("tool_status") == "API_ERROR" else None)
                    record = provider_error_record(case, provider_failure, case_events) if provider_failure else score_case(case, obs, exploratory=exploratory)
                    # Provider failures stay "failed" so a later approved --resume re-runs them instead of skipping.
                    record.update({"evaluation_status": "failed" if provider_failure else "complete", "evaluation_mode": evaluation_mode,
                                   "provider_requests": len(case_events), "provider_events": case_events})
                    records.append(record)
                    checkpoint_path.write_text(json.dumps({"status": "in_progress", "fingerprint": fingerprint, "records": records,
                        "estimate": estimate}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
                except RequestBudgetExceeded as exc:
                    stop_reason = str(exc)
                    stop_case, stop_events = case.case_id, (budget.events[start_event:] if budget else [])
                    break
            if stop_reason:
                remaining = [c for c in cases if c.case_id not in {r.get("case_id") for r in records}]
                records.extend(not_evaluated_record(c, stop_reason, stop_events if c.case_id == stop_case else None)
                               for c in remaining)
    finally:
        vietmap_v4._EVAL_REQUEST_BUDGET = previous_budget
    data = Path(cases_path).read_bytes()
    meta = {"schema_version": SCHEMA_VERSION, "git": _git(), "mode": mode, "evaluation_mode": evaluation_mode,
            "disclaimer": EXPLORATORY_DISCLAIMER if exploratory else None, "stage": stage, "split": split,
            "dataset": {"path": str(Path(cases_path)), "sha256": hashlib.sha256(data).hexdigest(),
                        "synthetic_cases": sum(c.synthetic for c in cases), "invalid_rows": errors},
            "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
            "confidence_note": "No calibrated probability exists; 'confident' = extracted without asking.",
            "live_guard": {"max_requests": max_requests, "actual_requests": budget.actual if budget else 0,
                           "stop_reason": stop_reason,
                           "request_events": budget.events if budget else [],
                           "estimate": estimate,
                           "resume": resume, "approval": approval}, "fingerprint": fingerprint}
    by_split = {name: compute_metrics([r for r in records if r["split"] == name]) for name in ("development", "holdout")}
    metrics = {"meta": meta, "overall": compute_metrics(records), "by_split": by_split,
               "by_group": group_metrics(records), "clarify": clarify_report(records),
               "exploratory_scope": exploratory_scope(records) if exploratory else None,
               "evaluation_mode": evaluation_mode, "disclaimer": meta["disclaimer"],
               "holdout_policy": "holdout is report-only; select_tuning_cases() rejects it"}
    (out / "results.jsonl").write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records), encoding="utf-8")
    (out / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    checkpoint_path.write_text(json.dumps({"status": "partial" if stop_reason else "complete", "fingerprint": fingerprint,
        "records": records, "estimate": estimate}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return metrics


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--cases", required=True)
    parser.add_argument("--out", required=True, help="directory under .tmp/")
    parser.add_argument("--stage", choices=["resolver", "graph"], default="resolver")
    parser.add_argument("--split", choices=["all", "development", "holdout"], default="all")
    parser.add_argument("--live", action="store_true", help="paid Vietmap API; also needs PARROTGO_EVAL_ALLOW_LIVE=1")
    parser.add_argument("--max-requests", type=int, help="required live safety ceiling; counts every actual HTTP request")
    parser.add_argument("--resume", action="store_true", help="resume completed cases from .tmp checkpoint")
    parser.add_argument("--dry-run", action="store_true", help="estimate requests into preflight.json without network")
    parser.add_argument("--exploratory", action="store_true",
                        help="score ai_assisted labels only; results are NOT real-world accuracy")
    parser.add_argument("--plan-live", action="store_true", help="with --dry-run: preflight a future live run (no network)")
    parser.add_argument("--approval-file", help="live only: owner-signed JSON from preflight approval_request.json; single use")
    args = parser.parse_args(argv)
    metrics = evaluate(args.cases, args.out, stage=args.stage, split=args.split, live=args.live, max_requests=args.max_requests,
                       resume=args.resume, dry_run=args.dry_run,
                       approval=json.loads(Path(args.approval_file).read_text(encoding="utf-8")) if args.approval_file else None,
                       plan_live=args.plan_live, exploratory=args.exploratory)
    if args.exploratory:
        print(EXPLORATORY_DISCLAIMER)
    if args.dry_run:
        print(json.dumps({k: v for k, v in metrics["meta"]["preflight"].items() if k != "estimate"} |
                         {k: metrics["meta"]["estimate"][k] for k in ("cases", "expected", "conservative")}, ensure_ascii=False))
        return
    print(json.dumps({k: metrics["overall"][k] for k in ("cases", "with_ground_truth", "missing_ground_truth", "outcomes")}, ensure_ascii=False))


if __name__ == "__main__":
    sys.path.insert(0, str(ROOT))
    main()
