"""Sessions HTTP routes."""

import asyncio

from fastapi import APIRouter, HTTPException, Request

from src.cli.runner import SessionRunner
from src.config import settings
from src.core.time_utils import now_iso
from src.services.admission import WEB_TTL
from src.services.voice_tuning import endpoint_delay
from src.testing import store as test_store
from src.web.presentation import extract_booking_state
from src.web.runtime import get_runtime
from src.web.schemas import CreateSessionRequest, TurnRequest
from src.services.service_area import service_label

router = APIRouter()


@router.post("/api/sessions")
async def create_session(payload: CreateSessionRequest, request: Request):
    """Start a caller session in the fixed northern service area."""
    runtime = get_runtime(request)
    from src.services.customer_auth import customer_required
    if customer_required(runtime):
        runtime.customer_auth.session(request, write=True, completed=True)
        raise HTTPException(409, 'Vui lòng dùng cuộc gọi LiveKit để giữ cùng hồ sơ dashboard')
    phone = payload.phone.strip() if payload.phone else "0988888888"
    name = payload.name.strip() if payload.name else "Quý khách"

    test_db_path = None
    if payload.test_run or payload.test_case:
        try:
            test_db_path = test_store.test_db(
                payload.test_run or "", payload.test_case or ""
            )
        except (ValueError, FileNotFoundError) as exc:
            raise HTTPException(400, str(exc))
    lease_id = runtime.reserve_user("web", WEB_TTL)
    try:
        runner = runtime.runner_factory(
            db_path=test_db_path,
            phone=phone,
            name=name,
            debug=settings.DEBUG,
        )
        session_id = runner.start_new_session()
        state = extract_booking_state(runner)
    except Exception:
        runtime.admission.release(lease_id, "web")
        raise

    greeting = f"ParrotGo chào {name}. Xe đón mình ở đâu ạ?"

    # Initial history
    history = [
        {
            "role": "bot",
            "text": greeting,
            "timestamp": now_iso(settings.SESSION_TIMEZONE),
        }
    ]

    runtime.sessions[session_id] = {
        "runner": runner,
        "lease_id": lease_id,
        "lock": asyncio.Lock(),
        "phone": phone,
        "name": name,
        "history": history,
        "created_at": now_iso(settings.SESSION_TIMEZONE),
    }

    return {
        "session_id": session_id,
        "phone": phone,
        "name": name,
        "service_area": service_label(),
        "answer_wait_seconds": settings.ANSWER_WAIT_SECONDS,
        "greeting": greeting,
        "booking_state": state,
        "endpoint_delay_ms": round(endpoint_delay(None) * 1000),
    }


@router.post("/api/sessions/{session_id}/turns")
async def process_turn(session_id: str, payload: TurnRequest, request: Request):
    from src.services.customer_auth import own_web_session
    own_web_session(request, session_id, write=True)
    runtime = get_runtime(request)
    session_data = runtime.active_web_session(session_id)
    async with session_data["lock"]:
        runtime.active_web_session(session_id)
        return await _process_turn(session_id, payload, request)


async def _process_turn(session_id: str, payload: TurnRequest, request: Request):
    """Handle a conversational turn from the user."""
    runtime = get_runtime(request)
    session_data = runtime.sessions.get(session_id)
    if not session_data:
        raise HTTPException(
            status_code=404, detail="Phiên làm việc không tồn tại hoặc đã hết hạn."
        )

    runner: SessionRunner = session_data["runner"]
    if runner.is_session_terminal():
        raise HTTPException(409, "Phiên đã kết thúc. Vui lòng bắt đầu cuộc gọi mới.")
    message = payload.message.strip()
    if not message:
        raise HTTPException(
            status_code=400, detail="Nội dung tin nhắn không được để trống."
        )

    # Record user message in history
    session_data["history"].append(
        {
            "role": "user",
            "text": message,
            "timestamp": now_iso(settings.SESSION_TIMEZONE),
        }
    )

    import time

    t0 = time.perf_counter()
    try:
        if payload.question_delivered is None:
            bot_response = await asyncio.to_thread(runner.handle_turn, message)
        else:
            bot_response = await asyncio.to_thread(runner.handle_turn, message, payload.heard_response_id, payload.question_delivered)
    except Exception:
        bot_response = (
            "Dạ hiện tại hệ thống đang bận một chút, quý khách vui lòng thử lại nhé ạ."
        )
    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    runtime.admission.renew(session_data["lease_id"], "web", WEB_TTL)

    print(f'⏱️ [TURN LATENCY] "{message}" -> {latency_ms} ms')

    # Record bot message in history
    session_data["history"].append(
        {
            "role": "bot",
            "text": bot_response,
            "timestamp": now_iso(settings.SESSION_TIMEZONE),
        }
    )

    is_terminal = runner.is_session_terminal()
    booking_state = extract_booking_state(runner)
    speech_state = runner.voice_snapshot()

    return {
        "session_id": session_id,
        "user_message": message,
        "bot_response": bot_response,
        "response_plan": speech_state.get('response_plan', []),
        "speech_rate": speech_state.get('speech_rate', 1.0),
        "resume_after_answer": speech_state.get('resume_after_answer', False),
        "question_response_id": (speech_state.get('presented_question') or {}).get('response_id'),
        "latency_ms": latency_ms,
        "is_terminal": is_terminal,
        "booking_state": booking_state,
        "latency_breakdown_ms": dict(runner.last_latency_ms),
        "endpoint_delay_ms": round(
            endpoint_delay(booking_state.get("last_bot_action")) * 1000
        ),
    }


@router.get("/api/sessions/{session_id}")
async def get_session(session_id: str, request: Request):
    """Retrieve full details and conversation history for a session."""
    from src.services.customer_auth import own_web_session
    own_web_session(request, session_id)
    runtime = get_runtime(request)
    session_data = runtime.sessions.get(session_id)
    if not session_data:
        raise HTTPException(status_code=404, detail="Phiên làm việc không tồn tại.")

    runner: SessionRunner = session_data["runner"]
    return {
        "session_id": session_id,
        "phone": session_data["phone"],
        "name": session_data["name"],
        "service_area": service_label(),
        "history": session_data["history"],
        "booking_state": extract_booking_state(runner),
    }


@router.delete("/api/sessions/{session_id}")
async def end_session(session_id: str, request: Request):
    """End and clean up a conversation session."""
    from src.services.customer_auth import own_web_session
    own_web_session(request, session_id, write=True)
    runtime = get_runtime(request)
    if session_id in runtime.sessions:
        data = runtime.sessions[session_id]
        async with data["lock"]:
            runtime.admission.release(data["lease_id"], "web")
            runtime.sessions.pop(session_id, None)
        return {"status": "success", "message": "Đã kết thúc phiên trò chuyện."}
    return {"status": "not_found"}


@router.post("/api/sessions/{session_id}/heartbeat")
async def session_heartbeat(session_id: str, request: Request):
    from src.services.customer_auth import own_web_session
    own_web_session(request, session_id, write=True)
    runtime = get_runtime(request)
    runtime.active_web_session(session_id)
    return {"status": "active"}
