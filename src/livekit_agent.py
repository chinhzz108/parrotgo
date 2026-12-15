"""
ParrotGo LiveKit Voice Agent
Tích hợp STT & TTS của Azure Speech vào hệ thống lõi ParrotGo (LiveKit Agents 1.x).
"""

import asyncio
import json
import logging
import os
import sys
from time import monotonic
from pathlib import Path
from typing import Any, Dict

from src.env_files import load_project_dotenv

# Load biến môi trường từ .env (tắt được bằng PARROTGO_DISABLE_DOTENV khi test)
PROJECT_ROOT = Path(__file__).resolve().parents[1]
load_project_dotenv()

# Đảm bảo bỏ AZURE_SPEECH_ENDPOINT sai lệch nếu còn sót trong môi trường
os.environ.pop("AZURE_SPEECH_ENDPOINT", None)

from livekit.agents import (
    Agent,
    AgentSession,
    AutoSubscribe,
    JobContext,
    JobProcess,
    WorkerOptions,
    cli,
)
from livekit.plugins import azure, silero

from src.cli.runner import SessionRunner
from src.config import settings
from src.services.admission import VOICE_TTL, admission
from src.services.latency import observe
from src.testing import store as test_store
from src.services.service_area import service_label


VOICE_PHRASE_LIST = [
    "ParrotGo", "Vinhomes Ocean Park", "Vinhomes Smart City",
    "AEON Mall", "Lotte Mall", "Lăng Bác", "Lăng Chủ tịch Hồ Chí Minh",
    "Đại học Bách Khoa", "Giáp Bát",
]

logger = logging.getLogger("livekit.agent")


async def _call_deadline_watchdog(ctx, deadline, controller_ref, session_ref, shutdown_state):
    """End one owned voice job when its monotonic call deadline is reached."""
    await asyncio.sleep(max(0.0, deadline - monotonic()))
    async with shutdown_state["lock"]:
        if shutdown_state["requested"]:
            return
        shutdown_state["requested"] = True
        controller = controller_ref.get("value")
        if controller is not None:
            await controller.aclose()
        session = session_ref.get("value")
        input_device = getattr(session, "input", None)
        disable = getattr(input_device, "set_audio_enabled", None)
        if disable is not None:
            result = disable(False)
            if hasattr(result, "__await__"):
                await result
        ctx.shutdown(reason="voice call duration exceeded")


def extract_booking_state(runner: SessionRunner) -> Dict[str, Any]:
    """Trích xuất state từ LangGraph để gửi qua WebRTC data channel về frontend."""
    if not runner.session_id:
        return {}

    config = {"configurable": {"thread_id": runner.session_id}}
    state_snap = runner.graph.get_state(config)
    if not state_snap or not state_snap.values:
        return {}

    vals = state_snap.values
    slots = vals.get("booking_slots", {})

    pickup = slots.get("pickup", {})
    dest = slots.get("destination", {})
    pickup_time = slots.get("pickup_time", {})
    vehicle_type = slots.get("vehicle_type", {})
    passengers = slots.get("passengers", {})

    return {
        "booking_status": vals.get("booking_status", "collecting"),
        "ready_to_book": vals.get("ready_to_book", False),
        "booking_revision": vals.get("booking_revision", 0),
        "is_terminal": vals.get("is_terminal", False),
        "booking_reference": vals.get("booking_reference"),
        "nlu_error": vals.get("nlu_error"),
        "primary_intent": vals.get("primary_intent"),
        "current_focus": vals.get("current_focus"),
        "turn_index": vals.get("turn_index", 0),
        "last_bot_action": vals.get("last_bot_action"),
        "service_area": service_label(),
        "slots": {
            "pickup": {
                "raw": pickup.get("raw"),
                "formatted": pickup.get("formatted"),
                "coords": pickup.get("coords"),
                "coords_purpose": "service_area_reference",
                "status": pickup.get("status", "empty"),
                "note": pickup.get("note"),
                "gate_id": pickup.get("gate_id"),
            },
            "destination": {
                "raw": dest.get("raw"),
                "formatted": dest.get("formatted"),
                "coords": dest.get("coords"),
                "coords_purpose": "service_area_reference",
                "status": dest.get("status", "empty"),
                "note": dest.get("note"),
            },
            "pickup_time": {
                "raw": pickup_time.get("raw"),
                "value": pickup_time.get("value"),
                "status": pickup_time.get("status", "empty"),
            },
            "vehicle_type": {
                "value": vehicle_type.get("value"),
                "status": vehicle_type.get("status", "empty"),
            },
            "passengers": {
                "value": passengers.get("value"),
                "status": passengers.get("status", "empty"),
            },
            "distance_km": slots.get("distance_km"),
            "duration_minutes": slots.get("duration_minutes"),
            "general_note": slots.get("general_note"),
        },
    }


SDK_METRICS = {
    "tts_metrics": (("ttfb", "voice_ttfb"),),
    "stt_metrics": (("duration", "sdk_stt_duration"),),
    "eou_metrics": (("end_of_utterance_delay", "sdk_eou_delay"), ("transcription_delay", "sdk_stt_transcription_delay")),
    "llm_metrics": (("ttft", "sdk_llm_ttft"),),
}

async def entrypoint(ctx: JobContext):
    if settings.DASHBOARD_ENABLED:
        import wave
        if not settings.HOLD_MUSIC_PATH or not Path(settings.HOLD_MUSIC_PATH).is_file():
            raise ValueError('Dashboard live worker requires HOLD_MUSIC_PATH (licensed mono or stereo PCM16 WAV)')
        with wave.open(settings.HOLD_MUSIC_PATH, 'rb') as music:
            if music.getnchannels() not in (1, 2) or music.getsampwidth() != 2 or music.getnframes() == 0 or music.getcomptype() != 'NONE':
                raise ValueError('Hold music must be nonempty mono or stereo PCM16 WAV')
    await ctx.connect(auto_subscribe=AutoSubscribe.AUDIO_ONLY)
    room_name = ctx.room.name
    if not await asyncio.to_thread(admission.claim_voice, room_name):
        logger.warning("Từ chối phòng không có chỗ đã được cấp: %s", room_name)
        ctx.shutdown(reason="missing or expired admission")
        return

    call_deadline = monotonic() + settings.VOICE_MAX_CALL_DURATION_SECONDS
    controller_ref = {"value": None}
    session_ref = {"value": None}
    shutdown_state = {"requested": False, "lock": asyncio.Lock()}
    watchdog = asyncio.create_task(_call_deadline_watchdog(
        ctx, call_deadline, controller_ref, session_ref, shutdown_state
    ))

    async def keep_slot():
        try:
            while True:
                await asyncio.sleep(30)
                if not await asyncio.to_thread(admission.renew, room_name, "voice", VOICE_TTL):
                    ctx.shutdown(reason="admission expired")
                    return
        except Exception:
            logger.exception("Không thể gia hạn chỗ cuộc gọi")
            ctx.shutdown(reason="admission unavailable")

    slot_task = asyncio.create_task(keep_slot())

    async def release_slot():
        slot_task.cancel()
        await asyncio.gather(slot_task, return_exceptions=True)
        await asyncio.to_thread(admission.release, room_name, "voice")

    ctx.add_shutdown_callback(release_slot)
    async def cancel_watchdog():
        if watchdog is asyncio.current_task():
            return
        watchdog.cancel()
        await asyncio.gather(watchdog, return_exceptions=True)

    ctx.add_shutdown_callback(cancel_watchdog)
    dashboard_store = None
    dashboard_room = None
    dashboard_voice = None
    if settings.DASHBOARD_ENABLED:
        from src.db.dashboard_store import DashboardStore
        dashboard_store = DashboardStore(settings.PERSISTENT_DB_PATH)
        await asyncio.to_thread(dashboard_store.check_schema)
        def get_dashboard_room():
            with dashboard_store._connection() as conn:
                row = conn.execute('SELECT * FROM dashboard_rooms WHERE room_name=?', (room_name,)).fetchone()
                return dict(row) if row else None
        dashboard_room = await asyncio.to_thread(get_dashboard_room)
    callback = bool(dashboard_room and dashboard_room['kind'] == 'callback')
    expected_customer = None
    if dashboard_room:
        # Initial room UUID is allocated before DashboardStore creates its call ID.
        expected_customer = 'customer-' + (dashboard_room['call_id'] if callback else room_name.removeprefix('parrotgo-call-'))
    if dashboard_room:
        from src.services.dashboard_voice import wait_for_customer
        # Register before waiting/initializing STT, TTS and the conversation runner.
        # A customer may leave before DashboardVoice.start installs its listeners.
        startup_disconnects = set()
        def disconnect_recorded(task):
            startup_disconnects.discard(task)
            if not task.cancelled() and task.exception():
                logger.warning('Unable to record customer disconnect during startup')
        def customer_left_early(peer):
            if peer.identity == expected_customer:
                task = asyncio.create_task(asyncio.to_thread(dashboard_store.end_customer, dashboard_room['call_id']))
                startup_disconnects.add(task)
                task.add_done_callback(disconnect_recorded)
        async def finish_startup_disconnects():
            await asyncio.gather(*startup_disconnects, return_exceptions=True)
        ctx.add_shutdown_callback(finish_startup_disconnects)
        ctx.room.on('participant_disconnected', customer_left_early)
        participant = await wait_for_customer(ctx, dashboard_store, dashboard_room['call_id'], expected_customer)
        if participant is None:
            await release_slot()
            ctx.shutdown(reason='customer cancelled before voice startup')
            return
    else:
        participant = await ctx.wait_for_participant(identity=expected_customer)
    try:
        raw_metadata = participant.metadata or ctx.room.metadata
        metadata = json.loads(raw_metadata) if raw_metadata else {}
    except Exception:
        metadata = {}
    if dashboard_store and not dashboard_room:
        if metadata.get('test_run') or metadata.get('test_case'):
            # Existing acceptance sessions own an isolated booking DB and stay outside dashboard.
            test_store.test_db(metadata.get('test_run',''),metadata.get('test_case',''))
            dashboard_store = None
        else:
            await release_slot()
            ctx.shutdown(reason='dashboard room missing')
            return

    phone = metadata.get("phone", "0988888888")
    name = metadata.get("name", "Quý khách")

    logger.info('Đang khởi tạo phiên thoại')

    # Khởi tạo phiên của ParrotGo (dùng chung src.cli.runner.SessionRunner)
    test_db_path = None
    if metadata.get("test_run") or metadata.get("test_case"):
        test_db_path = test_store.test_db(metadata.get("test_run", ""), metadata.get("test_case", ""))
    account_id = None
    resume_access_session = None
    if dashboard_store and dashboard_room:
        def get_owner():
            with dashboard_store._connection() as conn:
                return dict(conn.execute('SELECT account_id,resume_session_id FROM dashboard_calls WHERE call_id=?', (dashboard_room['call_id'],)).fetchone())
        owner = await asyncio.to_thread(get_owner)
        account_id, resume_access_session = owner['account_id'], owner['resume_session_id']
    if account_id and not await asyncio.to_thread(admission.owns_account, room_name, account_id):
        await release_slot()
        ctx.shutdown(reason='account admission ownership mismatch')
        return
    if account_id:
        def get_contact():
            with dashboard_store._connection() as conn:
                return dict(conn.execute('SELECT name,phone FROM customer_accounts WHERE account_id=?', (account_id,)).fetchone())
        contact = await asyncio.to_thread(get_contact)
        name, phone = contact['name'], contact['phone']
    guest_key = None
    if (settings.CUSTOMER_GUEST_CALLING_ENABLED and dashboard_room and not account_id and not test_db_path
            and metadata.get('guest') is True):
        # AUTH-01: the call row has no owning account (server-side fact); store under a per-call key and
        # collect the contact number in conversation. Never the 0988888888 placeholder.
        guest_key, phone, name = 'guest:' + dashboard_room['call_id'], '', 'Quý khách'
    runner = await asyncio.to_thread(SessionRunner, phone=phone, name=name, debug=False, db_path=test_db_path, account_id=account_id, guest_key=guest_key)
    if dashboard_store and not callback:
        await asyncio.to_thread(runner.start_new_session)
        await asyncio.to_thread(dashboard_store.update_snapshot, dashboard_room['call_id'], runner.session_id, {'name':name,'phone':phone,'slots':{},'booking_status':'collecting'})

    if dashboard_room and (await asyncio.to_thread(dashboard_store.detail, dashboard_room['call_id']))['lifecycle'] == 'ended':
        await release_slot()
        ctx.shutdown(reason='customer cancelled during voice initialization')
        return

    agent = Agent(
        instructions="Trợ lý tổng đài đặt xe ParrotGo thông minh qua giọng nói tiếng Việt.",
    )
    from src.services.templates import RESPONSE_TEMPLATES
    from src.services.voice_controller import FILLERS, StaticVoiceAudio, VoiceController, observe_metric
    from src.services.speech_profile import stt_languages

    tts = azure.TTS(voice="vi-VN-HoaiMyNeural", speech_endpoint=None)
    session = AgentSession(
        loop=asyncio.get_running_loop(), vad=ctx.proc.userdata["vad"],
        turn_handling={
            # STT/VAD supply events; VoiceController alone accepts turns and
            # interrupts. No automatic LLM invocation or second SDK detector.
            "turn_detection": "manual",
            "preemptive_generation": {"enabled": False},
            "interruption": {"enabled": False, "mode": "vad",
                             "discard_audio_if_uninterruptible": False,
                             "resume_false_interruption": False},
        },
        aec_warmup_duration=0.0,
        stt=azure.STT(language=stt_languages(),
                      segmentation_silence_timeout_ms=settings.VOICE_STT_SILENCE_MS,
                      phrase_list=VOICE_PHRASE_LIST),
        tts=tts,
    )
    session_ref["value"] = session
    publish_tasks: set[asyncio.Task] = set()
    publish_tail: asyncio.Task | None = None
    cache = ctx.proc.userdata.setdefault("static_voice_audio", StaticVoiceAudio())

    async def publish_event(event):
        try:
            await ctx.room.local_participant.publish_data(
                json.dumps(event, ensure_ascii=False), reliable=True)
        except Exception:
            logger.warning("Không gửi được sự kiện cuộc gọi về giao diện")

    sequence = 0
    def send_event(event):
        nonlocal sequence, publish_tail
        if dashboard_store and event.get('type') == 'turn_event':
            if (event.get('booking_state', {}).get('last_bot_action') or {}).get('action_type') == 'human_handoff':
                event = {**event, 'booking_state': {**event.get('booking_state',{}), 'is_terminal':False}, 'call_lifecycle':'waiting'}
        if dashboard_store and event.get('type') == 'voice_playback' and event.get('phase') == 'scheduled':
            controller.spawn(write_transcript(dashboard_store.append_transcript, dashboard_room['call_id'],room_name,event.get('segment_id') or event['response_id'],
                                              'bot','bot',event.get('text',''),is_final=False,occurred_at=__import__('time').time())
                             )
        sequence += 1
        event = {**event, "sequence": sequence}
        previous = publish_tail
        async def publish_in_order():
            if previous:
                await asyncio.gather(previous, return_exceptions=True)
            await publish_event(event)
        task = asyncio.create_task(publish_in_order())
        publish_tail = task
        publish_tasks.add(task)
        task.add_done_callback(publish_tasks.discard)

    controller = VoiceController(session, runner, send_event, cache, tts)
    controller_ref["value"] = controller
    terminal_close_task = None
    def close_when_terminal(reason='request completed'):
        nonlocal terminal_close_task
        if terminal_close_task:
            return
        async def close_after_playback():
            nonlocal terminal_close_task
            delivery_reason = await controller.wait_for_terminal_playout()
            if delivery_reason == 'delivered' and controller.enter_support_mode():
                # PROD-03: stay for read-only status questions; end_support() calls this again to close.
                terminal_close_task = None
                return
            controller.trace('terminal_shutdown', reason=delivery_reason)
            if publish_tasks:
                await asyncio.wait(tuple(publish_tasks), timeout=1)
            # Shutdown closes media/releases admission; DashboardVoice.close
            # records the ended lifecycle without delaying the audio loop.
            ctx.shutdown(reason=reason)
        terminal_close_task = asyncio.create_task(close_after_playback())
    controller.terminal_callback = close_when_terminal
    controller.close_callback = lambda: close_when_terminal('no response to restore choice')
    controller.delivery.required = True
    controller.delivery.available = True
    transcript_lock = asyncio.Lock()
    async def write_transcript(method, *args, **kwargs):
        async with transcript_lock:
            await asyncio.to_thread(method, *args, **kwargs)
    from src.services.transcript_segments import TranscriptSegments
    transcript_segments = TranscriptSegments()
    controller.set_text_mode(metadata.get('start_typed') is True)
    controller.resume_access_session = resume_access_session
    controller.resume_offer = await asyncio.to_thread(runner.db.resumable_request, authorized_session_id=controller.resume_access_session)
    if not isinstance(controller.resume_offer, dict):
        controller.resume_offer = None

    @session.on("metrics_collected")
    def on_metrics(event):
        metric = event.metrics
        for field in {"tts_metrics": ("ttfb",)}.get(metric.type, ()):
            value = getattr(metric, field, -1)
            if value >= 0:
                observe(f"voice_{field}", value * 1000)
                controller.event("voice_metric", stage=field, value_ms=value * 1000)
        # BE-01: persist SDK-reported durations under fixed names; absent or negative values are not recorded.
        for field, name in SDK_METRICS.get(metric.type, ()):
            value = getattr(metric, field, None)
            if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0:
                observe_metric(controller, name, value * 1000)

    @session.on("agent_state_changed")
    def on_agent_state(event):
        session.input.set_audio_enabled(not controller.terminal and not (dashboard_voice and dashboard_voice.detached))
        async def reconcile_terminal():
            controller.terminal = bool(await controller.bridge.call('is_session_terminal'))
            session.input.set_audio_enabled(not controller.terminal and not (dashboard_voice and dashboard_voice.detached))
        controller.spawn(reconcile_terminal())
        state = "thinking" if controller.preparing and event.new_state == "listening" else event.new_state
        controller.event("agent_state", state=state)

    @session.on("user_state_changed")
    def on_user_state(event):
        if event.new_state == "speaking":
            controller.on_speech_start()
        elif event.old_state == "speaking":
            controller.on_speech_end(getattr(event, "last_speaking_time", None))

    @session.on("user_input_transcribed")
    def on_user_transcript(event):
        item_id = transcript_segments.identify('bot-input', event.item_id, event.is_final)
        if dashboard_store and not (dashboard_voice and dashboard_voice.detached):
            controller.spawn(write_transcript(dashboard_store.append_transcript, dashboard_room['call_id'], room_name, item_id,
                                              'customer', 'bot-input', event.transcript, is_final=event.is_final, occurred_at=__import__('time').time()))
        controller.on_transcript(event.transcript, event.is_final, item_id)

    @session.on("close")
    def on_session_close(event):
        controller.closed = True
        for task in list(controller.tasks) + list(publish_tasks):
            task.cancel()
        if not (dashboard_voice and dashboard_voice.detached):
            ctx.shutdown(reason="voice session closed")

    async def cleanup_voice():
        if terminal_close_task and terminal_close_task is not asyncio.current_task():
            terminal_close_task.cancel()
            await asyncio.gather(terminal_close_task, return_exceptions=True)
        await controller.aclose()
        for task in list(publish_tasks):
            task.cancel()
        await asyncio.gather(*publish_tasks, return_exceptions=True)
        await tts.aclose()

    ctx.add_shutdown_callback(cleanup_voice)
    @ctx.room.on("data_received")
    def on_client_data(packet):
        if not packet.participant or packet.participant.identity != participant.identity:
            return
        try:
            event = json.loads(packet.data)
        except (ValueError, UnicodeDecodeError):
            return
        if isinstance(event, dict) and event.get("type") == "voice_clock_ping" and isinstance(event.get("id"), str):
            import time
            send_event({"type": "voice_clock_pong", "id": event["id"][:64],
                        "server_unix_ms": time.time() * 1000})
        elif isinstance(event, dict) and event.get('type') == 'input_mode' and type(event.get('typed')) is bool:
            controller.set_text_mode(event['typed'])
            controller.arm_answer_wait()
        elif isinstance(event, dict) and event.get('type') == 'voice_output_state':
            controller.on_output_state(event)
        elif isinstance(event, dict) and event.get('type') == 'voice_delivery_ack':
            controller.on_delivery_ack(event)
        elif isinstance(event, dict) and event.get('type') == 'booking_result_ack':
            controller.on_booking_result_ack(event)
        elif isinstance(event, dict) and event.get('type') == 'voice_input_state' and type(event.get('muted')) is bool:
            controller.input_muted = event['muted']
        elif isinstance(event, dict) and event.get('type') == 'voice_support_choice' and event.get('choice') == 'operator':
            controller.spawn(controller.request_support())
        elif isinstance(event, dict) and event.get('type') == 'resume_choice' and event.get('choice') in {'continue', 'new'}:
            controller.spawn(controller.choose_resume(event['choice']))

    if dashboard_store:
        from src.services.dashboard_voice import DashboardVoice
        dashboard_voice = DashboardVoice(ctx,dashboard_store,dashboard_room['call_id'],session,controller,runner,participant)
        ctx.add_shutdown_callback(dashboard_voice.close)
    if callback:
        await dashboard_voice.start(callback=True)
        return
    await session.start(agent, room=ctx.room)
    if dashboard_voice:
        dashboard_voice.started_bot = True
        await dashboard_voice.start()
    session.input.set_audio_enabled(True)
    if session.output.audio:
        from collections import deque
        sdk_playbacks = deque()
        def playback_started(event):
            if isinstance(getattr(event, 'created_at', None), (int, float)) and event.created_at < getattr(controller, 'playback_scheduled_unix', 0):
                return
            identity = dict(controller.delivery.current or {})
            sdk_playbacks.append(identity)
            controller.on_playback_started(identity.get('playback_id'))
        def playback_progressed(event):
            if sdk_playbacks:
                controller.on_playback_progress(event.offset, event.duration, sdk_playbacks[0].get('playback_id'))
        def playback_finished(event):
            # SDK 1.8 has no segment ID on this callback. Bind its ordered
            # lifecycle at start; the interrupt barrier settles the old handle
            # before a new turn may schedule another playback.
            identity = sdk_playbacks.popleft() if sdk_playbacks else None
            if not identity or identity != controller.delivery.current:
                return
            controller.on_playback_finished(event.interrupted, event.synchronized_transcript, identity['playback_id'])
            if dashboard_store:
                text = event.synchronized_transcript if event.interrupted else controller.active_text
                if text is not None and controller.response_id:
                    controller.spawn(write_transcript(dashboard_store.append_transcript,dashboard_room['call_id'],room_name,identity['segment_id'],
                                                      'bot','bot',text,is_final=True,occurred_at=__import__('time').time())
                                     )
                elif event.interrupted:
                    controller.spawn(write_transcript(dashboard_store.record_transcript_gap,dashboard_room['call_id'],room_name,'bot',__import__('time').time(),'interrupted_audio_unknown_prefix'))
        session.output.audio.on('playback_started', playback_started)
        session.output.audio.on('playback_progressed', playback_progressed)
        session.output.audio.on('playback_finished', playback_finished)

    async def warm_audio():
        warm_tts = azure.TTS(voice="vi-VN-HoaiMyNeural", speech_endpoint=None)
        try:
            # Fillers first; customer names and dynamic addresses never enter cache.
            static = tuple(t for t in RESPONSE_TEMPLATES.values() if "{" not in t)
            await cache.warm(warm_tts, FILLERS)
            await cache.warm(warm_tts, FILLERS, rate=.85)
            await cache.warm(warm_tts, static)
        except Exception:
            logger.warning("Không nạp được audio mẫu; tiếp tục dùng TTS streaming")
        finally:
            await warm_tts.aclose()

    if settings.VOICE_TTS_PREWARM_ENABLED:
        controller.spawn(warm_audio())
    greeting = f"ParrotGo chào {name}. Xe đón mình ở đâu ạ?"
    if controller.resume_offer:
        greeting = f'ParrotGo chào {name}. Mình muốn tiếp tục yêu cầu trước hay đặt mới ạ?'
        send_event({'type':'resume_offer', 'expires_at':controller.resume_offer['updated_at'] + 900})
    else:
        greeting_state = await controller.bridge.call('initialize_greeting', greeting)
        if isinstance(greeting_state, dict):
            controller.pending_action = greeting_state.get('last_bot_action') or {}
            controller.pending_text = greeting
    send_event({"type": "bot_greeting", "bot_response": greeting,
                "booking_state": extract_booking_state(runner)})
    await controller.speak(greeting, "greeting")


def prewarm(proc: JobProcess):
    """Prewarm models and database cache ahead of time to eliminate cold start."""
    from src.services.rag_client import require_ready
    require_ready()
    logger.info("Đang prewarm Silero VAD và cơ sở dữ liệu ParrotGo...")
    try:
        proc.userdata["vad"] = silero.VAD.load(min_speech_duration=0.05, min_silence_duration=settings.VOICE_VAD_SILENCE_SECONDS, prefix_padding_duration=0.3)
        SessionRunner(phone="0988888888", name="Prewarm", debug=False)
        from src.services.voice_controller import FILLERS, StaticVoiceAudio
        cache = StaticVoiceAudio()
        async def warm_fillers():
            if not settings.VOICE_TTS_PREWARM_ENABLED:
                return
            import aiohttp
            # Prewarm has no JobContext HTTP session and a 10-second SDK
            # initialization deadline. Own the temporary transport explicitly.
            async with aiohttp.ClientSession() as client:
                tts = azure.TTS(voice="vi-VN-HoaiMyNeural", speech_endpoint=None, http_session=client)
                try:
                    await asyncio.wait_for(cache.warm(tts, FILLERS), timeout=5)
                finally:
                    await tts.aclose()
        try:
            asyncio.run(warm_fillers())
        except Exception:
            logger.warning("Chưa nạp được audio mẫu khi khởi động; sẽ thử lại trong phiên")
        proc.userdata["static_voice_audio"] = cache
        logger.info("Prewarm hoàn tất! Hệ thống sẵn sàng phản hồi siêu tốc.")
    except Exception as e:
        logger.warning(f"Lưu ý trong quá trình prewarm: {e}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        getattr(sys.stdout, "reconfigure")(encoding="utf-8")

    cli.run_app(WorkerOptions(entrypoint_fnc=entrypoint, prewarm_fnc=prewarm))
