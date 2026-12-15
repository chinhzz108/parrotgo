"""Vietmap transport and mock/live orchestration."""

import copy
import re
from typing import Any

import httpx

from src.config import settings
from src.services.maps.candidates import _result, ambiguous_result
from src.services.maps.fixtures import MOCK_VIETMAP_FIXTURES
from src.services.maps.normalization import (
    UNIQUE_NATIONAL_POIS,
    _explicit_city,
    _text_key,
    normalize_lookup_key,
    preprocess_spoken_address,
)


class VietmapClient:
    def __init__(self, mode: str | None = None, api_key: str | None = None):
        self.mode = mode or settings.MAP_MODE
        self.api_key = api_key or settings.VIETMAP_API_KEY
        if self.mode == "live" and not self.api_key:
            raise ValueError("Live MAP_MODE requires VIETMAP_API_KEY configuration")
        self._client: httpx.Client | None = None
        from threading import Lock

        from src.services.ttl_cache import TTLCache

        self._v4_cache = TTLCache()
        self._http_lock = Lock()

    def _get_http_client(self) -> httpx.Client:
        with self._http_lock:
            if self._client is None or self._client.is_closed:
                self._client = httpx.Client(
                    timeout=getattr(settings, "MAP_TIMEOUT_SECONDS", 5.0)
                )
        return self._client

    def resolve_address(
        self,
        raw_address: str,
        role: str = "pickup",
        address_city: str | None = None,
        metadata: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        meta = metadata or {}
        if not isinstance(raw_address, str) or not raw_address.strip():
            return _result("NOT_FOUND")
        if "__TRIGGER_API_ERROR__" in raw_address:
            return _result("API_ERROR")
        cleaned_address = preprocess_spoken_address(raw_address)
        city = (
            meta.get("address_city")
            or _explicit_city(raw_address)
            or _explicit_city(cleaned_address)
            or address_city
        )
        if self.mode == "mock":
            return self._resolve_mock(raw_address, role, city, meta)
        from src.services.vietmap_v4 import resolve

        return resolve(self, cleaned_address, meta)

    def _resolve_mock(
        self,
        raw_address: str,
        role: str,
        address_city: str | None,
        metadata: dict[str, Any],
    ) -> dict[str, Any]:
        from src.db.in_memory_cache import normalize_city_key, strip_city_suffix

        query = (
            metadata.get("head_alley") or metadata.get("anchor_landmark") or raw_address
        )
        cleaned_query = preprocess_spoken_address(query)
        key = normalize_lookup_key(query)
        cleaned_key = normalize_lookup_key(cleaned_query)
        fixture = (
            MOCK_VIETMAP_FIXTURES.get(key)
            or MOCK_VIETMAP_FIXTURES.get(strip_city_suffix(query, address_city))
            or MOCK_VIETMAP_FIXTURES.get(cleaned_key)
            or MOCK_VIETMAP_FIXTURES.get(strip_city_suffix(cleaned_query, address_city))
        )
        if not fixture:
            # Check transposition variants: "ngach 16 ngo 51" vs "ngach 51/16"
            m1 = re.search(r"ngach\s+(\d+)\s+ngo\s+(\d+)", key)
            if m1:
                alt_key = re.sub(
                    r"ngach\s+\d+\s+ngo\s+\d+",
                    f"ngach {m1.group(2)}/{m1.group(1)}",
                    key,
                )
                fixture = MOCK_VIETMAP_FIXTURES.get(
                    alt_key
                ) or MOCK_VIETMAP_FIXTURES.get(strip_city_suffix(alt_key, address_city))
            else:
                m2 = re.search(r"ngach\s+(\d+)/(\d+)", key)
                if m2:
                    alt_key = re.sub(
                        r"ngach\s+\d+/\d+",
                        f"ngach {m2.group(2)} ngo {m2.group(1)}",
                        key,
                    )
                    fixture = MOCK_VIETMAP_FIXTURES.get(
                        alt_key
                    ) or MOCK_VIETMAP_FIXTURES.get(
                        strip_city_suffix(alt_key, address_city)
                    )

        if not fixture:
            # Flexible hybrid lookup: matches "15 le van luong" even if raw query includes ward/district/city
            # Also handle speech prefixes like "cho toi di", "don toi o", "toi o", "toi muon di", "doi dien", "ben canh"
            stripped_key = re.sub(
                r"^(?:cho\s+toi\s+di|cho\s+em\s+di|don\s+toi\s+o|don\s+em\s+o|toi\s+o|toi\s+muon\s+di|toi\s+muon\s+den|doi\s+dien|ben\s+canh|gan)\s+",
                "",
                key,
            ).strip()
            clean_stripped_key = re.sub(
                r"^(?:cho\s+toi\s+di|cho\s+em\s+di|don\s+toi\s+o|don\s+em\s+o|toi\s+o|toi\s+muon\s+di|toi\s+muon\s+den|doi\s+dien|ben\s+canh|gan)\s+",
                "",
                cleaned_key,
            ).strip()
            if stripped_key in MOCK_VIETMAP_FIXTURES:
                fixture = MOCK_VIETMAP_FIXTURES[stripped_key]
            elif clean_stripped_key in MOCK_VIETMAP_FIXTURES:
                fixture = MOCK_VIETMAP_FIXTURES[clean_stripped_key]
            else:
                for f_key, f_val in MOCK_VIETMAP_FIXTURES.items():
                    if (
                        key == f_key
                        or key.startswith(f_key + " ")
                        or key.startswith(f_key + ",")
                        or cleaned_key == f_key
                        or cleaned_key.startswith(f_key + " ")
                        or cleaned_key.startswith(f_key + ",")
                        or stripped_key == f_key
                        or stripped_key.startswith(f_key + " ")
                        or stripped_key.startswith(f_key + ",")
                        or clean_stripped_key == f_key
                        or clean_stripped_key.startswith(f_key + " ")
                        or clean_stripped_key.startswith(f_key + ",")
                    ):
                        fixture = f_val
                        break
        if fixture:
            from src.services.admin_normalizer import normalize_to_post_merger

            res = copy.deepcopy(fixture)
            res["formatted"], res["components"] = normalize_to_post_merger(
                res.get("formatted"), res.get("components")
            )
            res["components"]["district"] = None

            # Outside anchor modifier check (e.g. customer is opposite or beside a Mega POI)
            is_anchor_outside = (
                metadata
                and metadata.get("direction_modifier")
                in {"đối diện", "doi dien", "bên cạnh", "ben canh", "gần", "gan"}
            ) or any(dm in _text_key(raw_address) for dm in ["doi dien", "ben canh"])
            if is_anchor_outside and res.get("is_mega_poi"):
                res["is_mega_poi"] = False
                res["gate_resolved"] = True
                res["location_precision"] = "anchor"
                res["requires_confirmation"] = False
                res["note"] = (
                    "đối diện " + (res.get("formatted") or "")
                    if "doi dien" in _text_key(raw_address)
                    else "bên cạnh " + (res.get("formatted") or "")
                )
                return res

            # Unique national POIs: always anchor precision, not mega POI
            clean_k = _text_key(raw_address)
            if clean_k in UNIQUE_NATIONAL_POIS or any(
                p in clean_k for p in UNIQUE_NATIONAL_POIS
            ):
                res["location_precision"] = "anchor"
                res["is_mega_poi"] = False
                res["requires_confirmation"] = False
                return res

            fixture_city = res["components"].get("province_city")
            if (
                address_city
                and fixture_city
                and normalize_city_key(address_city) != normalize_city_key(fixture_city)
            ):
                candidate = {
                    "name": res["formatted"],
                    "formatted": res["formatted"],
                    "city": fixture_city,
                    "components": res["components"],
                    "coords": res["coords"],
                    "location_precision": res["location_precision"],
                    "place_id": res.get("place_id"),
                    "is_mega_poi": res.get("is_mega_poi", False),
                }
                return ambiguous_result([candidate], None, "city")
            if (
                role == "pickup"
                and res["location_precision"] == "poi"
                and not res.get("is_mega_poi")
            ):
                res["location_precision"] = "anchor"
                res["requires_confirmation"] = True
            return res
        road_key = strip_city_suffix(query, address_city)
        road_key = re.sub(r"^duong\s+", "", road_key)
        if road_key in {"nguyen trai", "cau giay", "le van luong"}:
            street = {
                "nguyen trai": "Nguyễn Trãi",
                "cau giay": "Cầu Giấy",
                "le van luong": "Lê Văn Lương",
            }[road_key]
            if not address_city:
                return _result(
                    "AMBIGUOUS",
                    formatted=f"Đường {street}",
                    components={"street": street},
                    location_precision="road",
                    clarification_kind="city",
                    candidates=[
                        {"city": "Hà Nội", "formatted": f"Đường {street}, Hà Nội"},
                        {
                            "city": "TP. Hồ Chí Minh",
                            "formatted": f"Đường {street}, TP. Hồ Chí Minh",
                        },
                    ]
                    if road_key == "nguyen trai"
                    else [],
                )
            return _result(
                "AMBIGUOUS" if role == "pickup" else "SUCCESS",
                formatted=f"Đường {street}, {address_city}",
                components={"street": street, "province_city": address_city},
                location_precision="road",
                clarification_kind="narrow",
            )
        return _result(
            "NOT_FOUND",
            components={"province_city": address_city} if address_city else {},
        )


vietmap_client = VietmapClient()
