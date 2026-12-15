"""ParrotGo CLI conversation runner."""

import argparse
import copy
import sys
import threading
import uuid
from time import monotonic
from dataclasses import dataclass
from typing import Any, Optional

from rich.console import Console

# Ensure UTF-8 encoding on Windows consoles
if hasattr(sys.stdout, "reconfigure"):
    getattr(sys.stdout, "reconfigure")(encoding="utf-8")
if hasattr(sys.stderr, "reconfigure"):
    getattr(sys.stderr, "reconfigure")(encoding="utf-8")
if hasattr(sys.stdin, "reconfigure"):
    getattr(sys.stdin, "reconfigure")(encoding="utf-8")

from pathlib import Path

from src.config import settings
from src.core.graph import build_parrotgo_graph
from src.core.state import create_initial_state
from src.core.time_utils import now_iso
from src.db.in_memory_cache import geo_cache
from src.db.sqlite_manager import (
    PersistenceError,
    SQLiteManager,
)
from src.services.latency import track_turn
from src.services.service_area import service_label

console_err = Console(stderr=True)


@dataclass
class PreparedTurn:
    turn_id: int
    version: int
    state: dict
    timings: dict[str, float]


class SessionRunner:
    def __init__(
        self,
        phone: str,
        name: str,
        city: Optional[str] = None,
        debug: bool = False,
        db_path: Optional[str] = None,
        account_id: Optional[str] = None,
        guest_key: Optional[str] = None,
    ):
        self.phone = phone
        self.guest_key = guest_key
        self.name = name
        # Kept as a compatibility argument for stored sessions, never a filter.
        self.city = None
        self._turn_lock = threading.Lock()
        self.debug = debug or settings.DEBUG
        self.db = SQLiteManager(db_path=db_path or settings.PERSISTENT_DB_PATH)
        self.db.account_id = account_id
        self.db.guest_key = guest_key
        snapshot = Path(settings.GEO_DATA_PATH)
        if snapshot.exists():
            geo_cache.hydrate_snapshot(snapshot)
        if not geo_cache.export_dataset()["places"]:
            seed = Path(__file__).resolve().parents[2] / "data" / "seed_data" / "places.json"
            if seed.exists():
                import json
                geo_cache.upsert_dataset(json.loads(seed.read_text(encoding="utf-8")))
                geo_cache.persist_snapshot(snapshot)
        self.graph = build_parrotgo_graph(db_manager=self.db)
        self.post_booking_turns: list[str] = []
        self.session_id: Optional[str] = None
        self.is_first_turn = True
        self.last_latency_ms: dict[str, float] = {}
        self._voice_epoch = 0
        self._state_version = 0
        self._nlu_engine = settings.NLU_ENGINE

    def start_new_session(self) -> str:
        """Initialize session in database and prepare conversation graph."""
        self._voice_epoch += 1
        self._state_version += 1
        self._nlu_engine = settings.NLU_ENGINE
        self.session_id = str(uuid.uuid4())
        started_at = now_iso(settings.SESSION_TIMEZONE)
        self.db.start_session(
            session_id=self.session_id,
            phone=self.phone,
            name=self.name,
            session_city=self.city,
            timezone=settings.SESSION_TIMEZONE,
            started_at=started_at,
        )
        self.is_first_turn = True
        if self.debug:
            console_err.print(
                f"[bold cyan][DEBUG][/bold cyan] Started session {self.session_id} for {self.name} ({self.phone})"
            )
        return self.session_id

    def handle_turn(self, utterance: str, heard_response_id: str | None = None,
                    question_delivered: bool | None = None) -> Optional[str]:
        with self._turn_lock:
            self._voice_epoch += 1
            self._state_version += 1
            with track_turn() as timings:
                try:
                    return self._handle_turn(utterance, heard_response_id, question_delivered)
                finally:
                    self.last_latency_ms = timings

    def voice_snapshot(self) -> dict:
        with self._turn_lock:
            if not self.session_id:
                return {}
            snapshot = self.graph.get_state({"configurable": {"thread_id": self.session_id}})
            return copy.deepcopy(snapshot.values or {})

    def initialize_greeting(self, text):
        with self._turn_lock:
            if not self.session_id:
                self.start_new_session()
            state = create_initial_state(self.session_id, self.phone, self.name, now_iso(settings.SESSION_TIMEZONE))
            state['nlu_engine'] = self._nlu_engine
            state['contact_required'] = bool(self.guest_key)
            action = {'action_type':'ask_slot', 'target_slots':['pickup'], 'metadata':{}}
            from src.services.response_planner import make_response_plan
            state.update(last_bot_action=action, current_focus='pickup', final_response_text=text)
            state.update(make_response_plan(state, action, text, {}, None))
            self.graph.update_state({'configurable': {'thread_id': self.session_id}}, state, as_node='persistence_node')
            self.is_first_turn = False
            return copy.deepcopy(state)

    def resume_request(self, request_id, authorized_session_id=None):
        """Restore only after caller choice, fenced by durable worker generation."""
        with self._turn_lock:
            if not self.session_id:
                self.start_new_session()
            checkpoint = self.db.resume_request(request_id, self.session_id, authorized_session_id=authorized_session_id)
            from src.core.nodes.state_reducer import revalidate_restored_time
            correction = revalidate_restored_time(checkpoint, now_iso(settings.SESSION_TIMEZONE))
            checkpoint.update(correction)
            if checkpoint.get('booking_status') == 'booked':
                from src.services.booking_outcome import booking_outcome
                checkpoint.update(booking_outcome(checkpoint, checkpoint.get('booking_id')))
            if correction:
                from src.services.response_planner import make_response_plan
                checkpoint.update(make_response_plan(checkpoint, checkpoint['last_bot_action'], checkpoint['final_response_text'], {}, None))
            self._voice_epoch += 1
            self._state_version += 1
            checkpoint.update(session_id=self.session_id, turn_index=0)
            self._nlu_engine = checkpoint.get('nlu_engine', 'legacy')
            response_id = uuid.uuid4().hex
            if checkpoint.get('presented_question'):
                checkpoint['presented_question']['response_id'] = response_id
            for part in checkpoint.get('response_plan') or []:
                part['response_id'] = response_id
            # A scheduled pickup can have expired during disconnection. Normal
            # reducer validation on the next turn must inspect it again.
            self.graph.update_state({'configurable': {'thread_id': self.session_id}}, checkpoint, as_node='persistence_node')
            self.is_first_turn = False
            return copy.deepcopy(checkpoint)

    def understanding_engine(self):
        return self._nlu_engine

    def understand_resume(self, utterance, turn_id, offer):
        """Prepare semantics without mutating a resumable request or checkpoint."""
        with self._turn_lock:
            if turn_id != self._voice_epoch or self.is_session_terminal():
                return None
            version = self._state_version
            state = copy.deepcopy(self.graph.get_state({'configurable': {'thread_id': self.session_id}}).values or {})
        from src.services.nlu.extractor import run_llm_extractor
        result = run_llm_extractor({
            'nlu_engine': 'model_v2', 'user_text': utterance,
            'timezone': settings.SESSION_TIMEZONE, 'turn_received_at': now_iso(settings.SESSION_TIMEZONE),
            'booking_slots': state.get('booking_slots') or {}, 'booking_revision': state.get('booking_revision', 0),
            'last_bot_action': state.get('last_bot_action'), 'presented_question': None,
            'resume_offer': {'available': bool(offer)},
        })
        with self._turn_lock:
            if turn_id != self._voice_epoch or version != self._state_version:
                return None
        return result

    def invalidate_voice_turn(self) -> int:
        """Linearize cancellation with commit; cancelling an executor is insufficient."""
        with self._turn_lock:
            self._voice_epoch += 1
            return self._voice_epoch

    def begin_voice_turn(self) -> int:
        with self._turn_lock:
            if not self.session_id:
                self.start_new_session()
            self._voice_epoch += 1
            return self._voice_epoch

    def prepare_voice_turn(self, utterance: str, turn_id: int, heard_bot_text: str | None = None,
                           question_delivered: bool | None = None, input_source: str = 'voice', *,
                           input_event: str = 'user', preunderstood: dict | None = None) -> PreparedTurn | None:
        with self._turn_lock:
            if not self.session_id or turn_id != self._voice_epoch or self.is_session_terminal():
                return None
            version = self._state_version
            config = {"configurable": {"thread_id": self.session_id}}
            snapshot = copy.deepcopy(self.graph.get_state(config).values or {})
            received_at = now_iso(settings.SESSION_TIMEZONE)
            if not snapshot:
                snapshot = create_initial_state(
                    session_id=self.session_id, customer_phone=self.phone,
                    customer_name=self.name, turn_received_at=received_at,
                    timezone=settings.SESSION_TIMEZONE,
                )
                snapshot['nlu_engine'] = self._nlu_engine
                snapshot['contact_required'] = bool(self.guest_key)
            snapshot.update(user_current_input=utterance, turn_received_at=received_at, input_source=input_source,
                            input_event=input_event, preunderstood=preunderstood)
            if not snapshot.get('last_bot_action') and not snapshot.get('turn_index'):
                snapshot['last_bot_action'] = {'action_type':'ask_slot', 'target_slots':['pickup'], 'metadata':{}}
            if heard_bot_text is not None:
                # The generated response in the checkpoint may never have played.
                # Do not expose unspoken choices to NLU as if the caller heard them.
                for message in reversed(snapshot.get("messages", [])):
                    if message.get("role") == "bot":
                        message["content"] = heard_bot_text
                        break
                question = snapshot.get('presented_question')
                if question and (question_delivered is False or question['text'] not in heard_bot_text):
                    snapshot['presented_question'] = None
                    snapshot['pending_suggestion'] = None
        # This graph owns its checkpoint and never calls persistence. Provider
        # work can outlive cancellation without touching the authoritative state.
        with track_turn() as timings:
            graph = build_parrotgo_graph(db_manager=self.db, persist=False)
            result = graph.invoke(snapshot, config=config)
        return PreparedTurn(turn_id, version, dict(result), dict(timings))

    def commit_voice_turn(self, prepared: PreparedTurn, *, deadline: float | None = None) -> Optional[str]:
        from src.core.nodes.persistence import persistence_node
        from src.services.latency import measure

        with self._turn_lock:
            if (prepared.turn_id != self._voice_epoch or prepared.version != self._state_version
                    or prepared.state.get("session_id") != self.session_id
                    or self.is_session_terminal()):
                return None
            if deadline is not None and monotonic() >= deadline:
                return None
            candidate = copy.deepcopy(prepared.state)
            with track_turn() as commit_timings:
                with measure("persistence"):
                    candidate.update(persistence_node(candidate, self.db))
            self.graph.update_state(
                {"configurable": {"thread_id": self.session_id}},
                candidate, as_node="persistence_node",
            )
            self.is_first_turn = False
            self._state_version += 1
            self.last_latency_ms = dict(prepared.timings)
            self.last_latency_ms["persistence"] = commit_timings["persistence"]
            self.last_latency_ms["turn_total"] += commit_timings["turn_total"]
            return candidate.get("final_response_text", "")

    def _handle_turn(self, utterance: str, heard_response_id: str | None = None,
                     question_delivered: bool | None = None) -> Optional[str]:
        """Invoke graph for single user turn."""
        if not self.session_id:
            self.start_new_session()

        received_at = now_iso(settings.SESSION_TIMEZONE)
        session_id = self.session_id or self.start_new_session()
        thread_id = session_id
        config: Any = {"configurable": {"thread_id": thread_id}}

        if self.is_first_turn:
            init_state = create_initial_state(
                session_id=session_id,
                customer_phone=self.phone,
                customer_name=self.name,
                turn_received_at=received_at,
                session_city=self.city,
                timezone=settings.SESSION_TIMEZONE,
            )
            init_state["user_current_input"] = utterance
            init_state['nlu_engine'] = self._nlu_engine
            init_state['contact_required'] = bool(self.guest_key)
            init_state['last_bot_action'] = {'action_type':'ask_slot', 'target_slots':['pickup'], 'metadata':{}}
            input_payload: Any = init_state
            self.is_first_turn = False
        else:
            input_payload: Any = {
                "user_current_input": utterance,
                "turn_received_at": received_at,
            }

        try:
            input_payload['input_source'] = 'voice' if question_delivered is not None else 'text'
            input_payload.update(input_event='user', preunderstood=None)
            if question_delivered is not None:
                previous = self.graph.get_state(config).values or {}
                question = previous.get('presented_question') or {}
                if not question_delivered or heard_response_id != question.get('response_id'):
                    input_payload.update(presented_question=None, pending_suggestion=None)
            result = self.graph.invoke(input_payload, config=config)
            bot_text = result.get("final_response_text", "")

            if self.debug:
                console_err.print(
                    f"[bold green][STATE][/bold green] status={result.get('booking_status')} "
                    f"ready={result.get('ready_to_book')} revision={result.get('booking_revision')}"
                )

            return bot_text
        except PersistenceError as pe:
            console_err.print(f"[bold red][PERSISTENCE ERROR][/bold red] {pe}")
            return "Dạ hiện tại em chưa thể xác nhận việc lưu yêu cầu, mình thử lại sau giúp em ạ."
        except Exception as e:
            if self.debug:
                console_err.print(f"[bold red][GRAPH ERROR][/bold red] {e}")
            raise

    def post_booking_turn(self, utterance: str) -> Optional[str]:
        """Read-only support after a committed booking; None when the session is not booked.

        It never runs the graph, writes the checkpoint or changes the booking. A change, cancel or staff request
        is stored as an operator follow-up task first; the reply says so only after that commit. ``handle_turn``
        keeps rejecting terminal sessions, so callers opt in explicitly."""
        with self._turn_lock:
            if not self.session_id:
                return None
            state = self.graph.get_state({"configurable": {"thread_id": self.session_id}}).values or {}
            if state.get("booking_status") != "booked":
                return None
            from src.services.post_booking import FOLLOW_UP_KINDS, booking_record, classify, post_booking_reply
            booking = booking_record(self.db, state.get("booking_id"))
            kind, recorded = classify(utterance), None
            if kind in FOLLOW_UP_KINDS and booking and booking.get("status") == "confirmed":
                recorded = self._record_follow_up(booking["booking_id"], kind, utterance)
            kind, reply = post_booking_reply(utterance, booking, state.get("response_language") or "vi",
                                             recorded=recorded, kind=kind)
            self.post_booking_turns.append(kind)
            return reply

    def _record_follow_up(self, booking_id: str, kind: str, utterance: str) -> bool:
        from src.db.operator_tasks import record_follow_up
        try:
            with self.db.get_connection() as conn:
                conn.execute("BEGIN IMMEDIATE")
                record_follow_up(conn, booking_id, kind, utterance)
            return True
        except Exception as exc:
            console_err.print(f"[bold red][FOLLOW-UP NOT RECORDED][/bold red] {type(exc).__name__}")
            return False

    def is_session_terminal(self) -> bool:
        """Check if current session has reached terminal status."""
        if not self.session_id:
            return False
        config: Any = {"configurable": {"thread_id": self.session_id}}
        current = self.graph.get_state(config)
        if current and current.values:
            return bool(current.values.get("is_terminal", False))
        return False


def run_interactive_cli():
    parser = argparse.ArgumentParser(description="ParrotGo CLI Booking Assistant")
    parser.add_argument("--phone", default=None, help="Customer phone number (Caller ID)")
    parser.add_argument("--name", default=None, help="Customer name (CRM profile)")
    parser.add_argument("--debug", action="store_true", help="Enable debug logs to stderr")
    parser.add_argument("--non-interactive", action="store_true", help="Skip interactive metadata prompts")

    args = parser.parse_args()

    phone = args.phone
    name = args.name

    # Interactive prompt if executed from a terminal without pre-supplied CLI arguments
    if not args.non_interactive and sys.stdin.isatty():
        if not phone or not name:
            console_err.print("\n[bold cyan]╔══════════════════════════════════════════════════════════════════════════╗[/bold cyan]")
            console_err.print("[bold cyan]║               PARROTGO VOICEBOT - THIẾT LẬP CUỘC GỌI                     ║[/bold cyan]")
            console_err.print("[bold cyan]╚══════════════════════════════════════════════════════════════════════════╝[/bold cyan]")
            console_err.print("[dim]Trong hệ thống thực tế, SĐT và Tên được lấy từ tín hiệu Caller ID và CRM tổng đài.[/dim]\n")

        if not phone:
            console_err.print("[bold yellow]1. Số điện thoại người gọi[/bold yellow] [dim](Nhấn Enter dùng mặc định '0988888888'):[/dim] ", end="")
            val = sys.stdin.readline().strip()
            phone = val if val else "0988888888"

        if not name:
            console_err.print("[bold yellow]2. Tên khách hàng[/bold yellow] [dim](Nhấn Enter dùng mặc định 'Quý khách'):[/dim] ", end="")
            val = sys.stdin.readline().strip()
            name = val if val else "Quý khách"

    else:
        phone = phone or "0988888888"
        name = name or "Quý khách"

    runner = SessionRunner(
        phone=phone,
        name=name,
        debug=args.debug,
    )
    runner.start_new_session()

    console_err.print(
        f"\n[bold green]✓ ParrotGo Assistant Ready[/bold green]\n"
        f"  • Khách hàng: [cyan]{name}[/cyan] ({phone})\n"
        f"  • Phục vụ: {service_label()}\n"
    )
    console_err.print("[dim]Nhập phát ngôn của bạn và nhấn Enter. Nhấn Ctrl+C hoặc EOF để thoát.[/dim]\n")

    try:
        while True:
            try:
                console_err.print("[bold blue]Khách:[/bold blue] ", end="")
                try:
                    utterance = input().strip()
                except (EOFError, KeyboardInterrupt):
                    break
                if not utterance:
                    continue

                response = runner.handle_turn(utterance)
                if sys.stdout.isatty() or sys.stdin.isatty():
                    console_err.print(f"[bold magenta]Bot:[/bold magenta] {response}\n")
                else:
                    # Pure TTS stream output when piped
                    print(response, flush=True)

                if runner.is_session_terminal():
                    console_err.print("\n[yellow]Phiên đặt xe đã hoàn thành/kết thúc.[/yellow]")
                    break
            except (KeyboardInterrupt, EOFError):
                break
    finally:
        console_err.print("\n[dim]Tạm biệt quý khách![/dim]")


if __name__ == "__main__":
    run_interactive_cli()
