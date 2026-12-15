"""Application-owned turn taking. No booking mutation for acknowledgments/noise."""

import asyncio
import copy
import logging
import re
import unicodedata
import uuid
from collections import deque
from contextlib import asynccontextmanager
from time import monotonic, perf_counter

from src.config import settings
from src.services.address_dialogue import TIMEOUT_MESSAGE
from src.services.latency import observe
from src.services.voice_metrics import default_metrics
from src.services.voice_tuning import endpoint_delay

logger = logging.getLogger(__name__)


# BE-01 persistent metrics: only real same-process perf_counter intervals; a missing start is counted, not guessed.
# Module functions (not methods) so partial controllers used by adapters and tests are safe; never raise.
def observe_metric(controller, name, value_ms):
    try:
        sink = getattr(controller, 'metrics', None)
        if sink is not None:
            sink.observe(name, value_ms)
    except Exception:
        pass


def count_metric(controller, name):
    try:
        sink = getattr(controller, 'metrics', None)
        if sink is not None:
            sink.count(name)
    except Exception:
        pass

FILLERS = (
    "Dạ, em kiểm tra địa chỉ một chút ạ.",
    "Dạ, em kiểm tra thông tin ạ.",
    "Dạ, mình chờ em một chút ạ.",
)


def normalize(text):
    text = unicodedata.normalize("NFD", text.lower().replace("đ", "d"))
    text = "".join(c for c in text if unicodedata.category(c) != "Mn")
    return " ".join(re.findall(r"\w+", text))


ACKS = {"u", "um", "a", "o", "uh", "uhm", "vang", "da", "ok", "okay",
        "hieu roi", "biet roi", "toi hieu roi", "minh hieu roi", "duoc", "duoc roi",
        "dung", "dung roi", "roi", "uh dung roi", "vang a", "da vang"}
APPROVALS = {"u", "vang", "da", "ok", "okay", "duoc", "duoc roi", "dung", "dung roi",
             "roi", "uh dung roi", "vang a", "da vang"}
STOP_ONLY = {"khoan", "khoan da", "dung lai", "dung", "cho toi noi", "cho minh noi",
             "doi chut", "cho chut", "tu tu"}


def classify(text, *, overlapping=False, question_delivered=False, action=None):
    value = normalize(text)
    if not value:
        return "empty"
    # 'dừng' and 'đúng' collide without accents; inspect the original first.
    if text.strip().lower().strip(".,!?") == "dừng":
        return "stop"
    from src.services.reply_polarity import polarity
    approval = value in APPROVALS or polarity(text) == 'confirm'
    if value in ACKS or approval:
        if value in APPROVALS and not overlapping and ((action or {}).get('metadata') or {}).get('acknowledgment_resumes'):
            return 'content'
        from src.services.reply_polarity import soft_confirm
        address_question = ((action or {}).get("action_type") == "confirm_slots" or (
            (action or {}).get("action_type") == "clarify_address"
            and ((action or {}).get("metadata") or {}).get("type") in {"confirm_place", "confirm_area", "confirm_composed"}))
        if soft_confirm(text) and question_delivered and not overlapping and address_question:
            return "content"              # CONV-01: hesitant yes to a delivered ADDRESS question (never booking/cancel)
        if (approval and question_delivered and not overlapping
                and ((action or {}).get("action_type") in {"confirm_slots", "confirm_booking", "confirm_cancel"}
                     or ((action or {}).get('metadata') or {}).get('type') == 'bridge_candidates'
                     or ((action or {}).get("metadata") or {}).get("has_pending_suggestion"))):
            return "content"
        return "backchannel"
    if value in STOP_ONLY:
        return "stop"
    return "content"


def resume_choice(text):
    """Return a choice plus untouched trailing business content."""
    value = normalize(text)
    match = re.match(r'^(?:(?:toi|minh|em)\s+(?:muon\s+)?)?(tiep tuc yeu cau truoc|tiep tuc|yeu cau cu|dat xe moi|dat moi|yeu cau moi)\b', value)
    if not match:
        return None, ''
    count = len(match.group().split())
    words = list(re.finditer(r'\w+', text))
    tail = text[words[count - 1].end():].lstrip(' ,;:.!?')
    return ('continue' if match[1] in {'tiep tuc yeu cau truoc', 'tiep tuc', 'yeu cau cu'} else 'new'), tail


def incomplete_address(text):
    value = normalize(text)
    return bool(re.search(r"(?:\b(?:o|tai|den|di|ngo|ngach|so|duong|phuong|xa|quan|tinh|va|nhung))$", value))


def likely_echo(text, bot_text):
    value = normalize(text)
    # Conservative supplement to browser AEC, not speaker identification.
    # Only long, verbatim bot-style phrases qualify; addresses/corrections do not.
    return (len(value.split()) >= 6 and value.startswith(("da ", "em ", "parrotgo "))
            and value in normalize(bot_text))


# BE-02 echo suppression. Text-only evidence, never acoustic proof: a transcript is treated as echo only when the
# caller's speech began while bot audio was playing, it has at least ECHO_MIN_WORDS words and every word appears
# contiguously in the current or previous bot utterance. A negation, correction, cancellation or stop word blocks
# the match unless the verbatim run is long (ECHO_STRONG_WORDS), because a customer rarely repeats that much of
# the bot word for word. Anything weaker is ambiguous and passes through as customer speech.
ECHO_MIN_WORDS = 4
ECHO_STRONG_WORDS = 8
ECHO_MAX_WORDS = 80                 # bounded comparison window per bot utterance
ECHO_INTENT_WORDS = {"khong", "chua", "sai", "nham", "doi", "sua", "thay", "huy", "thoi", "khoan", "dung", "chu",
                     "nhung", "ma", "khac", "lai"}


def echo_match(text, bot_texts):
    words = normalize(text).split()
    if len(words) < ECHO_MIN_WORDS or len(words) > ECHO_MAX_WORDS:
        return False
    if ECHO_INTENT_WORDS & set(words) and len(words) < ECHO_STRONG_WORDS:
        return False
    needle = " " + " ".join(words) + " "
    return any(needle in " " + " ".join(normalize(bot).split()[:ECHO_MAX_WORDS]) + " " for bot in bot_texts if bot)


class VoiceController:
    def model_understanding(self):
        runner = getattr(self, '_runner', None)
        return bool(runner and hasattr(runner, 'understanding_engine') and runner.understanding_engine() == 'model_v2')

    @property
    def runner(self):
        return self._runner

    @runner.setter
    def runner(self, value):
        self._runner = value
        if hasattr(self, 'bridge'):
            self.bridge.runner = value

    def __init__(self, session, runner, emit, audio_cache=None, tts=None):
        self.session, self.runner, self.emit = session, runner, emit
        self.audio_cache = audio_cache
        self.tts = tts
        self.tasks = set()
        self.closed = False
        self.text_mode = False
        # Cross-channel fencing: once text input is selected, late STT finals
        # must not enter the shared runner until voice is explicitly restored.
        self.input_epoch = 0
        self.input_muted = False
        self.user_speaking = False
        self.speech_started = None
        self.user_finished = None
        self.final_parts = []
        self.partial = ""
        self.segments = set()
        self.seen_segments = deque(maxlen=256)
        self.endpoint_task = self.overlap_task = self.recovery_task = self.answer_task = None
        self.processing = None
        self.preparing = False
        self.carry_input = ""
        self.current_input = ""
        self.current_turn = None
        self.response_id = None
        self.playback = None
        self.active_text = ""
        self.handle = None
        self.paused = False
        self.ducked = False
        self.overlapping = False
        self.interrupted = False
        self.question_delivered = False
        self.pending_action = {}
        self.pending_text = ""
        self.played_text = ""
        self.played_prefix = ''
        self.remaining_parts = []
        self.speech_rate = 1.0
        self.first_audio_turns = set()

        self.response_origin = None
        self.response_end_unix_ms = None
        self.control_counts = {}
        self.recent_bot_texts = deque(maxlen=2)      # BE-02: current + previous bot utterance for echo matching
        self.overlap_playback = False                # caller speech began while bot audio was playing
        self.metrics = default_metrics()      # BE-01: off by default; never raises, never read by voice decisions
        self.interrupt_requested_at = None
        self.delivery_started_at = None
        from src.services.runner_bridge import RunnerBridge
        self.bridge = RunnerBridge(runner)
        self.invalidation = None
        self.terminal = False
        self.stt_watchdog = self.progress_watchdog = None
        self.reject_until_speech = False
        self.awaiting_stt_final = False
        self.useful_audio_turns = set()
        self.trace_sequence = 0
        from src.services.output_delivery import OutputDelivery
        self.delivery = OutputDelivery()
        self.delivering_question = False
        self.resume_offer = None
        self.resume_failures = 0
        self.resume_access_session = None
        self.resuming = False
        self.terminal_callback = None
        self.close_callback = None
        self.playback_started_event = None
        self.last_output_progress = None
        self.delivery_prompted = False
        self.terminal_delivery = None
        self.support_mode = self.support_done = False   # PROD-03: read-only post-booking support
        self.support_turns = 0
        from src.services.voice_cost_guard import start_session
        self.session_budget, self.session_budget_token = start_session()
        self.session_deadline = self.session_budget.expires_at

    def set_text_mode(self, enabled):
        """Switch input channel without creating a second conversation state."""
        enabled = bool(enabled)
        if self.text_mode == enabled:
            return None
        self.input_epoch += 1
        self.text_mode = enabled
        if enabled:
            self.cancel(self.endpoint_task)
            self.cancel(self.stt_watchdog)
            self.cancel(self.progress_watchdog)
            self.final_parts.clear()
            self.segments.clear()
            self.partial = ''
            self.awaiting_stt_final = False
            if self.busy():
                self._interrupt()
        return getattr(self, 'invalidation', None)

    def notify_terminal(self, state):
        if state.get('booking_status') not in {'booked', 'canceled'} or self.support_mode:
            return
        if self.terminal_delivery is None:
            # Input may be disabled before SDK emits VAD end. Retire input
            # watchdogs/duck tasks so they cannot pause the committed goodbye.
            for task in (self.answer_task, self.endpoint_task, self.overlap_task, self.recovery_task,
                         self.stt_watchdog, self.progress_watchdog):
                if task is not asyncio.current_task():
                    self.cancel(task)
            self.user_speaking = self.awaiting_stt_final = False
            self.partial = ''
            self.final_parts.clear()
            self.segments.clear()
            self.restore(false_alarm=False)
            self.terminal_delivery = {
                'result_id': uuid.uuid4().hex, 'booking_id': state.get('booking_id'),
                'booking_reference': state.get('booking_reference'),
                'booking_status': state['booking_status'], 'text': state.get('final_response_text') or '',
                'playback': None, 'finished': False, 'failed': False,
                'acknowledged': not self.delivery.required, 'progress': perf_counter(),
            }
            self.event('booking_result', session_id=self.runner.session_id,
                       **{k: self.terminal_delivery[k] for k in ('result_id', 'booking_reference', 'booking_status', 'text')})
            self.trace('terminal_committed')
        if self.terminal_callback:
            self.terminal_callback()

    def enter_support_mode(self):
        """After the booked result was delivered, answer status questions instead of hanging up.

        Only the committed booking is read (``SessionRunner.post_booking_turn``); the graph never runs again."""
        final = self.terminal_delivery
        if (not settings.VOICE_POST_BOOKING_SUPPORT_ENABLED or self.closed or self.support_mode or self.support_done
                or not final or final['booking_status'] != 'booked' or final['failed'] or not final['acknowledged']
                or monotonic() >= self.session_deadline):
            return False
        self.support_mode, self.terminal, self.support_turns = True, False, 0
        self.pending_text, self.pending_action, self.question_delivered = '', {}, False
        self.reject_until_speech = False
        self.trace('support_mode_entered')
        self.arm_answer_wait()
        return True

    async def end_support(self, reason):
        if not self.support_mode:
            return
        self.support_mode, self.support_done, self.terminal = False, True, True
        for task in (self.answer_task, self.endpoint_task, self.overlap_task, self.recovery_task,
                     self.stt_watchdog, self.progress_watchdog):
            if task is not asyncio.current_task():
                self.cancel(task)
        deadline = perf_counter() + settings.VOICE_CLOSE_TIMEOUT_SECONDS
        while self.playback is not None and not self.closed and perf_counter() < deadline:
            await asyncio.sleep(.05)
        self.trace('support_mode_ended', reason=reason)
        if self.terminal_callback and not self.closed:
            self.terminal_callback(reason)

    async def _support_idle(self):
        idle = settings.VOICE_POST_BOOKING_IDLE_SECONDS
        if self.text_mode:
            idle = max(idle, settings.VOICE_POST_BOOKING_TEXT_IDLE_SECONDS)
        await asyncio.sleep(idle)
        if self.support_mode and not self.user_speaking and not self.busy() and not self.final_parts and not self.partial:
            await self.end_support('post-booking support idle')

    async def _support_turn(self, text, turn_id):
        if text == TIMEOUT_MESSAGE or monotonic() >= self.session_deadline:
            return
        reply = await self.bridge.call('post_booking_turn', text)
        if reply is None or self.closed or not self.support_mode or turn_id != self.current_turn:
            self.trace('discarded', reason='stale_support_turn')
            return
        self.support_turns += 1
        kind = (getattr(self.runner, 'post_booking_turns', None) or [None])[-1]
        self.event('post_booking_support', session_id=self.runner.session_id, kind=kind,
                   booking_reference=(self.terminal_delivery or {}).get('booking_reference'))
        self.pending_text, self.question_delivered = '', False
        await self.speak(reply, 'response')
        if self.support_turns >= settings.VOICE_POST_BOOKING_MAX_TURNS and self.support_mode:
            await self.end_support('post-booking support turn limit')

    def on_booking_result_ack(self, event):
        final = self.terminal_delivery
        # The client never receives the internal booking UUID; the random result_id fences the acknowledgement.
        if final and event.get('result_id') == final['result_id'] and event.get('booking_reference') == final['booking_reference']:
            final['acknowledged'] = True

    async def wait_for_terminal_playout(self):
        deadline = perf_counter() + settings.VOICE_CLOSE_TIMEOUT_SECONDS
        progress = self.last_output_progress
        await asyncio.sleep(min(.05, settings.VOICE_CLOSE_TIMEOUT_SECONDS/4))
        while not self.closed:
            final = self.terminal_delivery
            if final:
                if final['acknowledged'] and (final['finished'] or final['failed']):
                    return 'output_failed' if final['failed'] else 'delivered'
                current_progress = final['progress']
                # Booking commit and terminal notification happen before the
                # response audio is prefetched.  Keep the job alive while the
                # current turn is still producing that terminal audio; the
                # normal close timeout remains the bound for a stalled call.
                if final['playback'] is None and self.processing is not None and not self.processing.done():
                    deadline = max(deadline, perf_counter() + settings.VOICE_AUDIO_TIMEOUT_SECONDS)
            else:
                if not self.busy():
                    return 'idle'
                current_progress = self.last_output_progress
            if current_progress != progress:
                progress = current_progress
                deadline = perf_counter() + settings.VOICE_CLOSE_TIMEOUT_SECONDS
            if perf_counter() >= deadline:
                self.trace('terminal_delivery_timeout')
                return 'delivery_timeout'
            await asyncio.sleep(min(.05, settings.VOICE_CLOSE_TIMEOUT_SECONDS/4))

    async def request_support(self):
        """An authenticated explicit UI choice must not wait for broken STT."""
        if self.closed or self.terminal:
            return
        self.resume_offer = None
        self.reject_until_speech = False
        self.cancel(self.endpoint_task)
        self.cancel(self.stt_watchdog)
        self.cancel(self.progress_watchdog)
        if self.busy():
            self._interrupt()
        self.user_speaking = self.awaiting_stt_final = False
        self.partial = ''
        self.final_parts.clear()
        self.segments.clear()
        self.text_mode = True
        self.current_turn = await self.begin_turn()
        self.interrupted = self.overlapping = False
        self.restore(false_alarm=False)
        self.launch_process('Cho tôi gặp tổng đài viên', self.current_turn)

    async def resume_choice_failed(self, *, silence=False):
        self.resume_failures += 1
        if silence and self.resume_failures >= 3:
            try:
                await asyncio.wait_for(self.speak('Em xin kết thúc vì chưa nhận được lựa chọn. Yêu cầu trước vẫn được giữ. Mình gọi lại khi thuận tiện nhé.', 'recovery'), settings.VOICE_CLOSE_TIMEOUT_SECONDS)
            finally:
                if self.close_callback:
                    self.close_callback()
            return
        text = ('Mình muốn tiếp tục yêu cầu trước hay đặt mới ạ?' if self.resume_failures < 2 else
                'Mình có thể chọn tiếp tục hoặc đặt mới trên màn hình, nhập nội dung, hoặc nhờ tổng đài viên hỗ trợ ạ.')
        if self.resume_failures >= 2:
            self.event('voice_health', status='stt_stalled', can_type=True, can_handoff=True)
        await self.speak(text, 'recovery')

    async def choose_resume(self, choice):
        if self.resuming or not self.resume_offer or choice not in {'continue', 'new'}:
            return False
        self.resuming = True
        try:
            return await self._apply_resume(choice)
        finally:
            self.resuming = False

    async def _apply_resume(self, choice):
        if self.busy():
            self._interrupt()
            if self.invalidation:
                await asyncio.shield(self.invalidation)
        offer, self.resume_offer = self.resume_offer, None
        if choice == 'continue':
            try:
                state = await self.bridge.call('resume_request', offer['request_id'], self.resume_access_session)
            except Exception:
                logger.warning('Unable to restore committed request')
                self.resume_offer = offer
                await self.speak('Yêu cầu trước chưa thể khôi phục. Mình nhập nội dung hoặc nhờ tổng đài viên hỗ trợ nhé.', 'recovery')
                return True
            self.terminal = bool(state.get('is_terminal'))
            self.notify_terminal(state)
            self.pending_action = state.get('last_bot_action') or {}
            self.pending_text = (state.get('presented_question') or {}).get('text') or state.get('final_response_text') or 'Xe đón mình ở đâu ạ?'
            self.question_delivered = False
            await self.speak(('Yêu cầu đã được lưu. ' if state.get('booking_id') else 'Mình tiếp tục yêu cầu trước nhé. ') + self.pending_text, 'recovery')
        else:
            self.pending_action = {'action_type':'ask_slot', 'target_slots':['pickup'], 'metadata':{}}
            self.pending_text = 'Xe đón mình ở đâu ạ?'
            await self.bridge.call('initialize_greeting', self.pending_text)
            self.question_delivered = False
            await self.speak(self.pending_text, 'recovery')
        self.event('resume_resolved', choice=choice)
        return True

    def count(self, name):
        self.control_counts[name] = self.control_counts.get(name, 0) + 1
        self.event('voice_counter', name=name, count=self.control_counts[name])
        count_metric(self, 'voice_' + name)

    def spawn(self, coro):
        task = asyncio.create_task(coro)
        self.tasks.add(task)
        task.add_done_callback(self.tasks.discard)
        task.add_done_callback(self._task_done)
        return task

    def _task_done(self, task):
        if not task.cancelled() and task.exception():
            logger.error("Voice controller task failed category=%s", type(task.exception()).__name__)

    def launch_process(self, text, turn_id, was_interrupted=False, *, understanding=None, input_event='user'):
        self.accepted_turn, self.accepted_at = turn_id, perf_counter()
        task = self.spawn(self._process(text, turn_id, was_interrupted, understanding=understanding, input_event=input_event)) if understanding is not None or input_event != 'user' else self.spawn(self._process(text, turn_id, was_interrupted))
        self.processing = task
        def finished(done):
            if self.processing is done:
                self.processing = None
                self.arm_answer_wait()
        task.add_done_callback(finished)

    @staticmethod
    def cancel(task):
        if task and not task.done():
            task.cancel()

    def event(self, event_type, **data):
        self.emit({"type": event_type, "turn_id": self.current_turn, "response_id": self.response_id,
                   **(self.delivery.current or {}),
                   "speech_end_unix_ms": self.response_end_unix_ms, **data})

    def on_output_state(self, event):
        if event.get('protocol') != 1 or type(event.get('available')) is not bool:
            return
        was_available = self.delivery.available
        self.delivery.output_state(event['available'])
        if not self.delivery.available:
            self.question_delivered = False
        elif (not was_available and self.pending_text and not self.terminal
              and self.playback != 'greeting'):
            async def repeat_when_ready():
                while self.busy() and not self.closed:
                    await asyncio.sleep(.05)
                await asyncio.sleep(.1)
                if not self.closed and self.delivery.available and not self.question_delivered:
                    await self.speak(self.pending_text, 'recovery')
            self.spawn(repeat_when_ready())

    def on_delivery_ack(self, event):
        accepted = self.delivery.acknowledge(event)
        if accepted:
            started = getattr(self, 'delivery_started_at', None)
            if started is None:
                count_metric(self, 'voice_metric_missing')
            else:                                     # server scheduling -> server receipt of the client ACK
                observe_metric(self, 'client_delivery_ack', (perf_counter() - started) * 1000)
                self.delivery_started_at = None
        if accepted and self.delivering_question:
            self.question_delivered = self.delivery.eligible

    def trace(self, stage, **data):
        self.trace_sequence += 1
        if stage.startswith('terminal_'):
            logger.info('terminal_delivery stage=%s turn_id=%s result_id=%s reason=%s',
                        stage, self.current_turn, (self.terminal_delivery or {}).get('result_id'), data.get('reason'))
        self.event('voice_trace', stage=stage, trace_sequence=self.trace_sequence, **data)

    async def begin_turn(self):
        if self.invalidation:
            await asyncio.shield(self.invalidation)
        return await self.bridge.call('begin_voice_turn')

    def busy(self):
        return self.playback is not None or (self.processing is not None and not self.processing.done())

    def restore(self, false_alarm=True):
        if self.interrupted:
            self.paused = self.ducked = False
            return
        if self.paused or self.ducked:
            self.count('restore')
            if false_alarm:
                # BE-02: provisional duck/pause ended without a confirmed interruption. Counted once per cycle
                # (paused/ducked reset below); a transcript-level judgement, not an acoustically verified false positive.
                count_metric(self, 'voice_false_barge_in')
        if self.paused and self.session.output.audio:
            self.session.output.audio.resume()
        self.paused = self.ducked = False
        self.event("voice_control", command="restore", gain=1.0)

    def on_speech_start(self):
        if self.closed or self.terminal:
            return
        self.text_mode = False
        self.reject_until_speech = False
        self.user_speaking = True
        self.awaiting_stt_final = True
        self.speech_started = perf_counter()
        self.cancel(self.answer_task)
        self.cancel(self.endpoint_task)
        self.cancel(self.recovery_task)
        self.cancel(self.stt_watchdog)
        self.cancel(self.progress_watchdog)
        self.progress_watchdog = self.spawn(self._stt_progress_timeout())
        self.overlapping = self.overlapping or self.busy()
        self.overlap_playback = self.playback is not None
        if self.overlapping:
            self.cancel(self.overlap_task)
            self.overlap_task = self.spawn(self._suspect())

    async def _suspect(self):
        await asyncio.sleep(settings.VOICE_DUCK_SECONDS)
        if not self.user_speaking or self.interrupted:
            return
        self.ducked = True
        self.count('duck')
        self.event("voice_control", command="duck", gain=10 ** (-9 / 20))
        await asyncio.sleep(max(0, settings.VOICE_PAUSE_SECONDS - settings.VOICE_DUCK_SECONDS))
        if self.user_speaking and not self.interrupted and self.playback:
            output = self.session.output.audio
            if output and output.can_pause:
                output.pause()
                self.paused = True
                self.count('pause')
                self.event("voice_control", command="pause")

    def on_speech_end(self, last_speaking_time=None):
        self.user_speaking = False
        # SDK event timestamps use wall time; convert an elapsed duration instead
        # of subtracting server timestamps from the browser's performance clock.
        import time
        lag = max(0, time.time() - last_speaking_time) if last_speaking_time else 0
        self.user_finished = perf_counter() - lag
        if self.speech_started is not None and self.user_finished >= self.speech_started:
            observe_metric(self, 'voice_vad_speech', (self.user_finished - self.speech_started) * 1000)
        self.event("voice_stage", stage="vad_end_detected", server_unix_ms=time.time() * 1000)
        self.cancel(self.overlap_task)
        self._schedule_endpoint()
        if self.partial or self.awaiting_stt_final:
            self.cancel(self.stt_watchdog)
            self.stt_watchdog = self.spawn(self._stt_final_timeout())
        if self.overlapping or self.interrupted:
            self.cancel(self.recovery_task)
            self.recovery_task = self.spawn(self._recover())

    def on_transcript(self, text, is_final, segment_id=None):
        if self.closed or self.terminal or self.reject_until_speech:
            return
        if self.text_mode and segment_id and not str(segment_id).startswith('text-'):
            self.trace('discarded', reason='stale_voice_after_text_switch', utterance_id=segment_id)
            return
        text = text.strip()
        if not text:
            return
        if is_final and segment_id and segment_id in self.seen_segments:
            self.trace('discarded', reason='duplicate_final', utterance_id=segment_id)
            return
        model_v2 = VoiceController.model_understanding(self)
        if self._echo(text):
            self.event("voice_stage", stage="echo_discarded")
            if is_final:                             # the echo never becomes a turn or an STT timeout
                self.awaiting_stt_final = False
                self.partial = ""
                self.cancel(self.stt_watchdog)
                self.cancel(self.progress_watchdog)
            return
        self.cancel(self.answer_task)
        self.event("user_transcript", text=text, is_final=is_final, segment_id=segment_id)
        overlapping = self.overlapping or self.busy()
        verdict = self._barge_in_verdict(text, overlapping)
        if self.busy() and (verdict == 'stop' or verdict == 'content' and (is_final or not settings.VOICE_FINAL_INTERRUPTION_ENABLED)):
            began = perf_counter()
            self._interrupt()
            if is_final:
                observe('voice_final_to_interrupt', (perf_counter() - began) * 1000)
        if is_final:
            self.awaiting_stt_final = False
            self.cancel(self.stt_watchdog)
            self.cancel(self.progress_watchdog)
            self.trace('final_received', utterance_id=segment_id)
            key = (segment_id, text)
            if key not in self.segments:
                self.final_parts.append(text)
                self.segments.add(key)
                if segment_id:
                    self.seen_segments.append(segment_id)
            self.partial = ""
            # Measured only when the caller already stopped speaking; otherwise unknown (None), never 0.
            stt_ms = (perf_counter() - self.user_finished) * 1000 if not self.user_speaking and self.user_finished is not None else None
            if stt_ms is not None:
                observe_metric(self, 'voice_stt_final', stt_ms)
            self.event("voice_stage", stage="stt_final", server_elapsed_ms=stt_ms)
            if not self.user_speaking:
                if self.user_finished is None:
                    self.user_finished = perf_counter()
                self._schedule_endpoint()
        else:
            self.awaiting_stt_final = True
            if text != self.partial:
                self.cancel(self.progress_watchdog)
                self.progress_watchdog = self.spawn(self._stt_progress_timeout())
                if not self.user_speaking:
                    self.cancel(self.stt_watchdog)
                    self.stt_watchdog = self.spawn(self._stt_final_timeout())
            self.partial = text
            self.cancel(self.endpoint_task)

    async def _stt_final_timeout(self):
        await asyncio.sleep(settings.VOICE_STT_FINAL_TIMEOUT_SECONDS)
        if self.closed or self.user_speaking or not (self.partial or self.awaiting_stt_final):
            return
        self.partial = ''
        self.awaiting_stt_final = False
        self.reject_until_speech = True
        self.cancel(self.endpoint_task)
        # Earlier final segments remain available when the caller repeats the
        # unfinished tail. Never promote the partial to a business turn.
        self.session.clear_user_turn()
        if not self.busy():
            self.restore()
        self.trace('discarded', reason='stt_final_timeout')
        count_metric(self, 'voice_stt_final_timeout')
        if self.busy():
            self._interrupt()
        if self.final_parts:
            self.carry_input = '; '.join(filter(None, [self.carry_input, ' '.join(self.final_parts)]))
            self.final_parts.clear()
            self.segments.clear()
        self.current_turn = await self.begin_turn()
        if self.terminal:
            return
        self.interrupted = self.overlapping = False
        self.response_origin = perf_counter()
        self.launch_process(TIMEOUT_MESSAGE, self.current_turn, input_event='timeout') if VoiceController.model_understanding(self) else self.launch_process(TIMEOUT_MESSAGE, self.current_turn)

    async def _stt_progress_timeout(self):
        await asyncio.sleep(settings.VOICE_STT_PROGRESS_TIMEOUT_SECONDS)
        if not self.closed and not self.text_mode and not self.input_muted and (self.user_speaking or self.partial):
            self.event('voice_health', status='stt_stalled', can_type=True, can_handoff=True)
            self.trace('discarded', reason='stt_no_progress')
            count_metric(self, 'voice_stt_no_progress')

    def _barge_in_verdict(self, text, overlapping):
        """BE-02 shared gate. Overlapping speech is judged by the same rules for both engines, so a backchannel or
        an approval said over an undelivered question never interrupts or reaches NLU. Without overlap, model_v2
        keeps whole-utterance understanding."""
        if VoiceController.model_understanding(self) and not overlapping:
            return 'content'
        return classify(text, overlapping=overlapping, question_delivered=self.question_delivered, action=self.pending_action)

    def _echo(self, text):
        overlapped = bool(getattr(self, 'overlap_playback', False))
        # Legacy keeps its original rule unchanged; model_v2 discards echo only for speech that began over bot
        # audio, so non-overlapping turns still reach the model whole.
        legacy = not VoiceController.model_understanding(self)
        if self.playback and (legacy or overlapped) and likely_echo(text, self.active_text):
            return True
        return overlapped and echo_match(text, getattr(self, 'recent_bot_texts', ()))

    def _interrupt(self):
        if self.interrupted:
            return
        self.interrupted = True
        self.overlapping = True
        # voice_barge_in_stop starts here (server interruption request) and ends at the server-side interrupted
        # playout callback. It does not prove audio stopped at the customer's speaker and is not client-confirmed.
        self.interrupt_requested_at = perf_counter()
        if self.preparing:
            self.carry_input = self.current_input
        self.invalidation = self.spawn(self._settle_interrupt(self.handle))
        if self.processing and not self.processing.done():
            self.count('cancel_work')
        self.cancel(self.processing)
        output = self.session.output.audio if self.session and hasattr(self.session, 'output') else None
        if output and hasattr(output, 'clear_buffer'):
            try:
                output.clear_buffer()
            except Exception:
                pass
        self.paused = self.ducked = False
        self.session.interrupt(force=True)
        self.event("voice_control", command="interrupt")
        self.count('interrupt')
        self.question_delivered = False

    async def _settle_interrupt(self, old_handle=None):
        await self.bridge.call('invalidate_voice_turn')
        if old_handle is not None:
            import inspect
            if inspect.isawaitable(old_handle):
                await asyncio.wait_for(asyncio.shield(old_handle), settings.VOICE_CLOSE_TIMEOUT_SECONDS)
        state = await self.bridge.call('voice_snapshot')
        self.terminal = bool(state.get('is_terminal', False)) and not self.support_mode
        self.notify_terminal(state)
        self.trace('invalidated', committed_terminal=self.terminal)
        if self.terminal and not self.closed:
            await self.speak(state.get('final_response_text') or 'Yêu cầu đã được lưu ạ.', 'recovery')

    def _schedule_endpoint(self):
        self.cancel(self.endpoint_task)
        if self.final_parts and not self.partial and not self.user_speaking:
            self.endpoint_task = self.spawn(self._endpoint())

    async def _endpoint(self):
        while self.resuming and not self.closed:
            await asyncio.sleep(.05)
        text = " ".join(self.final_parts)
        delay = endpoint_delay(self.pending_action)
        # PR-09E.2 (B10): a yes/no cancellation answer ("Hủy đi.") is not an unfinished address.
        if incomplete_address(text) and (self.pending_action or {}).get("action_type") != "confirm_cancel":
            delay = 2.5
        if getattr(self, 'support_mode', False):
            delay = settings.VOICE_SHORT_ENDPOINT_SECONDS   # no address is collected after booking
        elapsed = perf_counter() - (self.user_finished or perf_counter())
        await asyncio.sleep(max(0, delay - elapsed))
        if self.user_speaking or self.partial or self.closed:
            return
        if self.user_finished is not None:
            observe_metric(self, 'voice_endpoint', (perf_counter() - self.user_finished) * 1000)
        self.final_parts.clear()
        utterance_ids = [sid for sid, _ in self.segments if sid]
        self.segments.clear()
        self.session.clear_user_turn()
        if self.resume_offer and VoiceController.model_understanding(self):
            await self._model_resume(text)
            return
        if self.resume_offer:
            value = normalize(text).strip(' .!?')
            choice, tail = resume_choice(text)
            if choice:
                accepted = await self.choose_resume(choice)
                if accepted and tail and not self.resume_offer and not self.closed and not self.terminal:
                    self.current_turn = await self.begin_turn()
                    self.launch_process(tail, self.current_turn)
            elif 'tong dai vien' in value or 'nhan vien' in value:
                self.resume_offer = None
                self.current_turn = await self.begin_turn()
                self.launch_process('Cho tôi gặp tổng đài viên', self.current_turn)
            else:
                await self.resume_choice_failed()
            return
        # CONV-01: speech that began on the question's last syllable is not an overlap once delivery evidence
        # (question_delivered, set only by a completed, non-interrupted playout) shows the question was heard.
        overlapping = self.overlapping and not (self.question_delivered and not self.busy())
        verdict = self._barge_in_verdict(text, overlapping)
        if getattr(self, 'support_mode', False) and verdict == "backchannel" and not overlapping and not self.busy():
            verdict = "content"   # a repeated "yes" after booking gets "already saved", not silence
        if verdict == "backchannel":
            self.restore()
            self.overlapping = False
            if self.delivery.required and self.pending_text and not self.question_delivered and not self.delivery_prompted and not self.busy():
                self.delivery_prompted = True
                self.event('voice_health', status='output_unavailable', can_type=True)
                await self.speak('Mình vui lòng bật loa hoặc tải lại trang để nghe lại câu hỏi. Mình cũng có thể nhập nội dung ạ.', 'recovery')
            self.arm_answer_wait()
            return
        if verdict == "stop":
            self._interrupt()
            self.cancel(self.recovery_task)
            self.recovery_task = self.spawn(self._recover())
            return
        self.cancel(self.recovery_task)
        if verdict == "content":
            was_interrupted = self.interrupted
            if self.busy():
                self._interrupt()
            if not self.interrupted and (self.paused or self.ducked):
                self.restore(false_alarm=False)
            if self.carry_input:
                # Preserve both uncommitted segments. Whole-turn NLU owns
                # self-correction; cancellation must not erase earlier facts.
                text = self.carry_input + "; " + text
            self.interrupted = self.overlapping = False
            self.current_input = text
            self.current_turn = await self.begin_turn()
            if self.terminal:
                return
            self.trace('accepted', utterance_ids=utterance_ids)
            self.response_origin = self.user_finished or perf_counter()
            import time
            self.response_end_unix_ms = (time.time() - (perf_counter() - self.response_origin)) * 1000
            self.first_audio_turns = {t for t in self.first_audio_turns if t == self.current_turn}
            self.useful_audio_turns = {t for t in self.useful_audio_turns if t == self.current_turn}
            self.launch_process(text, self.current_turn, was_interrupted)

    async def _recover(self):
        await asyncio.sleep(settings.VOICE_RECOVERY_SECONDS)
        if self.user_speaking or self.closed or self.final_parts:
            return
        if self.partial or self.awaiting_stt_final:
            # Resume audio after an uncertain overlap without discarding STT.
            # The final watchdog still owns recognition recovery.
            self.restore()
            return
        self.partial = ""
        self.session.clear_user_turn()
        self.restore()
        self.overlapping = False
        if self.interrupted:
            self.interrupted = False
            self.count('recovery')
            if self.carry_input:
                text, self.carry_input = self.carry_input, ''
                self.current_turn = await self.begin_turn()
                self.current_input = text
                self.launch_process(text, self.current_turn)
                return
            await self.speak(self.recovery_text(), "recovery")
        else:
            self.arm_answer_wait()

    def recovery_text(self):
        if self.remaining_parts:
            return ' '.join(part['text'] for part in self.remaining_parts)
        if self.pending_text:
            return self.pending_text
        return "Em đang nghe ạ. Mình nói tiếp giúp em nhé?"

    async def _model_resume(self, text):
        offer = self.resume_offer
        self.current_turn = await self.begin_turn()
        turn = self.current_turn
        from src.services.deadline import run_before
        try:
            result = await asyncio.wait_for(asyncio.to_thread(run_before,
                perf_counter() + settings.VOICE_CORE_TIMEOUT_SECONDS,
                self.runner.understand_resume, text, turn, offer), settings.VOICE_CORE_TIMEOUT_SECONDS)
        except Exception:
            if not self.closed and turn == self.current_turn and self.resume_offer is offer:
                await self.speak('Em đang gặp trục trặc khi xử lý. Yêu cầu trước vẫn được giữ, mình thử lại hoặc nhờ tổng đài viên nhé.', 'recovery')
            return
        if result is None or self.closed or turn != self.current_turn or self.resume_offer is not offer:
            return
        choice = result.get('session_choice')
        if not choice:
            if 'request_operator' not in result.get('intents', []):
                await self.resume_choice_failed()
                return
            self.resume_offer = None
        else:
            await self.choose_resume(choice)
            if self.resume_offer or self.closed or self.terminal:
                return
        if result.get('extracted_slots') or result.get('question_tasks') or 'request_operator' in result.get('intents', []):
            result = {**result, 'session_choice': None}
            self.current_turn = await self.begin_turn()
            self.launch_process(text, self.current_turn, understanding=result)

    async def _process(self, text, turn_id, was_interrupted=False, *, understanding=None, input_event='user'):
        if self.closed or turn_id != self.current_turn:
            return
        if self.support_mode:
            await self._support_turn(text, turn_id)
            return
        from src.services.utterance import conversation_control
        control = ((understanding or {}).get('conversation_control') or {}) if understanding is not None or VoiceController.model_understanding(self) else conversation_control(text) or {}
        if control.get('command') in {'slow', 'normal'}:
            self.speech_rate = .85 if control['command'] == 'slow' else 1.0
        filler_text = FILLERS[0] if re.search(r"\b(don|den|dia chi|duong|phuong|ngo)\b", normalize(text)) else FILLERS[1]
        filler = self.spawn(self._filler(turn_id, filler_text))
        self.preparing = True
        self.event("agent_state", state="thinking")
        self.event("voice_stage", stage="core_start")
        prefetched = []
        try:
            kwargs = {'input_source':'text'} if self.text_mode else {}
            if VoiceController.model_understanding(self) or input_event != 'user' or understanding is not None:
                kwargs.update(input_event=input_event, preunderstood=understanding)
            accepted = self.accepted_at if getattr(self, 'accepted_turn', None) == turn_id else perf_counter()
            self.audio_deadline = accepted + settings.VOICE_AUDIO_TIMEOUT_SECONDS
            from src.services.deadline import run_before
            prepared = await asyncio.wait_for(asyncio.to_thread(run_before, accepted + settings.VOICE_CORE_TIMEOUT_SECONDS,
                self.runner.prepare_voice_turn, text, turn_id, self.played_text, self.question_delivered, **kwargs), settings.VOICE_CORE_TIMEOUT_SECONDS)
            if prepared is None or turn_id != self.current_turn or self.closed:
                self.trace('discarded', reason='stale_preparation')
                return
            self.trace('extracted', slot_names=[u.get('slot_name') for u in prepared.state.get('turn_extracted_slots') or []])
            if VoiceController.model_understanding(self):
                self.speech_rate = prepared.state.get('speech_rate', self.speech_rate)
            self.trace('prepared')
            if prepared.state.get("booking_status") == "booking_pending" and not self.question_delivered:
                await self._finish_filler(filler)
                await self.speak(self.recovery_text(), "recovery")
                return
            if (not VoiceController.model_understanding(self) and was_interrupted and not prepared.state.get("turn_extracted_slots")
                    and set(prepared.state.get("intents") or []) <= {"unclear", "chit_chat"}
                    and not prepared.state.get('outing_event')
                    and not prepared.state.get('address_role_needed')
                    and not prepared.state.get('conversation_control')
                    and not prepared.state.get("nlu_error")):
                await self._finish_filler(filler)
                if self.carry_input:
                    retained, self.carry_input = self.carry_input, ''
                    self.current_turn = await self.begin_turn()
                    self.current_input = retained
                    self.launch_process(retained, self.current_turn)
                    return
                self.count('recovery')
                await self.speak(self.recovery_text(), "recovery")
                return
            if monotonic() >= self.session_deadline:
                await self._finish_filler(filler)
                return
            reply = await self.bridge.call('commit_voice_turn', prepared, deadline=self.session_deadline)
            self.preparing = False
            if reply is None or self.closed or turn_id != self.current_turn:
                return
            if (input_event != 'timeout' if VoiceController.model_understanding(self) else text != TIMEOUT_MESSAGE):
                self.carry_input = ''
            self.event("voice_stage", stage="core_end", latency_breakdown_ms=self.runner.last_latency_ms)
            state = await self.bridge.call('voice_snapshot')
            self.terminal = bool(state.get('is_terminal', False))
            self.notify_terminal(state)
            self.trace('committed', booking_revision=state.get('booking_revision', 0))
            question = state.get('presented_question')
            self.pending_action = copy.deepcopy((question or {}).get('action') or state.get("nlu_resume_action") or state.get("last_bot_action") or {})
            if state.get('resume_after_answer'):
                self.pending_action = {'action_type':'general_reply', 'metadata':{'acknowledgment_resumes':True}}
            if not state.get("nlu_resume_action"):
                self.pending_text = question['text'] if question else (reply if 'presented_question' not in state else '')
                self.question_delivered = False
                self.played_text = ''
            self.speech_rate = state.get('speech_rate', 1.0)
            if self.tts is not None and hasattr(self.tts, 'update_options'):
                from livekit.plugins.azure.tts import ProsodyConfig
                self.tts.update_options(prosody=ProsodyConfig(rate=self.speech_rate))
            self.event("turn_event", session_id=self.runner.session_id, user_message=text,
                       bot_response=reply, latency_breakdown_ms=self.runner.last_latency_ms,
                       booking_state={"is_terminal": state.get("is_terminal", False),
                                      "booking_reference": state.get('booking_reference'),
                                      "booking_status": state.get('booking_status'),
                                      "booking_revision": state.get("booking_revision", 0),
                                      "last_bot_action": self.pending_action})
            self.remaining_parts = copy.deepcopy(state.get('response_plan') or [{'kind':'question','text':reply}])
            from src.services.audio_prefetch import AudioPrefetch
            parts = list(self.remaining_parts)
            for index, part in enumerate(parts):
                if not prefetched:
                    prefetched.append(AudioPrefetch(lambda part=part: self.ready_audio(part['text'], deadline=accepted + settings.VOICE_AUDIO_TIMEOUT_SECONDS)))
                current_audio = prefetched.pop(0)
                try:
                    audio = await current_audio.audio()
                    if index + 1 < len(parts):
                        next_part = parts[index + 1]
                        prefetched.append(AudioPrefetch(lambda part=next_part: self.ready_audio(part['text'])))
                    await self._finish_filler(filler)
                    while not self.terminal and (self.user_speaking or self.partial or self.final_parts):
                        await asyncio.sleep(0.05)
                    if turn_id != self.current_turn or self.interrupted:
                        break
                    await self.speak(part['text'], "response", audio=audio, response_id=part.get('response_id'),
                                     first_audio_deadline=None if turn_id in self.useful_audio_turns else accepted + settings.VOICE_AUDIO_TIMEOUT_SECONDS)
                    if turn_id == self.current_turn and not self.interrupted:
                        self.remaining_parts.pop(0)
                finally:
                    await current_audio.close()
        except asyncio.TimeoutError:
            self.cancel(filler)
            self.session.interrupt(force=True)
            await asyncio.gather(filler, return_exceptions=True)
            await self.bridge.call('invalidate_voice_turn')
            state = await self.bridge.call('voice_snapshot')
            self.trace('discarded', reason='turn_deadline')
            if not self.closed and turn_id == self.current_turn:
                await self.speak(state.get('final_response_text') if state.get('booking_id') else 'Em chưa xử lý kịp yêu cầu. Mình thử lại hoặc nhập nội dung giúp em nhé?', 'recovery')
        except asyncio.CancelledError:
            raise
        except Exception as error:
            logger.error("Voice turn failed; retaining committed state category=%s", type(error).__name__)
            await self._finish_filler(filler)
            if not self.closed and turn_id == self.current_turn:
                if self.terminal_delivery:
                    self.terminal_delivery['failed'] = True
                    self.event('voice_health', status='terminal_output_failed')
                else:
                    await self.speak("Dạ hệ thống đang bận một chút, mình thử lại giúp em ạ.", "recovery")
        finally:
            for pending in prefetched:
                await pending.close()
            self.cancel(filler)
            if turn_id == self.current_turn:
                self.preparing = False
                self.arm_answer_wait()

    async def _finish_filler(self, task):
        if self.playback == "filler":
            await asyncio.wait_for(asyncio.shield(task), max(.001, getattr(self, 'audio_deadline', perf_counter()+settings.VOICE_AUDIO_TIMEOUT_SECONDS)-perf_counter()))
        else:
            self.cancel(task)
            if task:
                await asyncio.gather(task, return_exceptions=True)

    @asynccontextmanager
    async def ready_audio(self, text, deadline=None):
        if self.tts is not None and hasattr(self.tts, 'update_options'):
            from livekit.plugins.azure.tts import ProsodyConfig
            self.tts.update_options(prosody=ProsodyConfig(rate=self.speech_rate))
        cache_key = text if self.speech_rate == 1.0 else (text, self.speech_rate)
        if self.audio_cache and self.audio_cache.contains(cache_key):
            yield self.audio_cache.frames(cache_key)
        elif self.tts is None:
            yield None
        else:
            started = perf_counter()
            from src.services.voice_cost_guard import reserve
            reserve("tts")
            async with self.tts.synthesize(text) as stream:
                try:
                    if deadline is None:
                        first = await anext(stream)
                    else:
                        first = await asyncio.wait_for(anext(stream), max(.001, deadline-perf_counter()))
                except StopAsyncIteration:
                    raise RuntimeError("TTS produced no audio") from None
                elapsed = (perf_counter() - started) * 1000
                observe("voice_tts_first_byte", elapsed)
                observe_metric(self, "voice_tts_first_byte", elapsed)
                self.event("voice_metric", stage="tts_first_byte", value_ms=elapsed)
                async def frames():
                    yield first.frame
                    async for chunk in stream:
                        yield chunk.frame
                yield frames()

    async def _filler(self, turn_id, text):
        await asyncio.sleep(settings.VOICE_FILLER_DELAY_SECONDS)
        if (self.closed or turn_id != self.current_turn or self.user_speaking
                or self.playback or not self.audio_cache or self.interrupted):
            return
        key = text if self.speech_rate == 1.0 else (text, self.speech_rate)
        if not self.audio_cache.contains(key):
            return  # Never start an uncached TTS request just to fill silence.
        await self.speak(text, "filler")

    async def speak(self, text, kind, audio=None, response_id=None, first_audio_deadline=None):
        if self.closed:
            return
        self.cancel(self.answer_task)
        response_id = response_id or uuid.uuid4().hex
        self.response_id, self.playback = response_id, kind
        self.active_text = text
        recent = getattr(self, 'recent_bot_texts', None)
        if recent is not None:
            recent.append(text)
        import time
        self.playback_scheduled_unix = time.time()
        self.playback_started_event = asyncio.Event()
        self.played_prefix = self.played_text
        if self.delivery.required and self.delivery.current and not self.delivery.acknowledged and getattr(self, 'delivery_started_at', None) is not None:
            count_metric(self, 'voice_delivery_ack_missing')   # previous output never acknowledged by the client
        playback_id = self.delivery.start(response_id, uuid.uuid4().hex)['playback_id']
        self.delivery_started_at = perf_counter()
        final = self.terminal_delivery
        terminal_playback = bool(final and kind in {'response', 'recovery'} and final['text'] and text.endswith(final['text']))
        if terminal_playback:
            final.update(playback=dict(self.delivery.current), finished=False, failed=False, progress=perf_counter())
            self.trace('terminal_tts_scheduled')
        self.delivering_question = bool((kind in {'response', 'greeting'} and text == self.pending_text)
            or (kind == 'recovery' and self.pending_text and text.endswith(self.pending_text)))
        self.event("voice_playback", phase="scheduled", kind=kind, text=text)
        # Only this controller may interrupt, via session.interrupt(force=True).
        # Otherwise SDK VAD can cut audio before our final/echo/ACK guards run.
        kwargs = {"allow_interruptions": False, "add_to_chat_ctx": False}
        if audio is not None:
            kwargs["audio"] = audio
        elif self.audio_cache and self.audio_cache.contains(text if self.speech_rate == 1.0 else (text, self.speech_rate)):
            kwargs["audio"] = self.audio_cache.frames(text if self.speech_rate == 1.0 else (text, self.speech_rate))
        handle = None
        try:
            handle = self.session.say(text, **kwargs)
            self.handle = handle
            if first_audio_deadline is None:
                await handle
            else:
                played = asyncio.ensure_future(handle)
                started = asyncio.create_task(self.playback_started_event.wait())
                try:
                    done, _ = await asyncio.wait({played, started}, timeout=max(0, first_audio_deadline-perf_counter()), return_when=asyncio.FIRST_COMPLETED)
                    if not done:
                        self.session.interrupt(force=True)
                        raise asyncio.TimeoutError('No useful output before deadline')
                    await played
                finally:
                    started.cancel()
                    played.cancel()
                    await asyncio.gather(started, played, return_exceptions=True)
            if not handle.interrupted and playback_id == (self.delivery.current or {}).get('playback_id'):
                self.played_text = ' '.join(filter(None, [self.played_prefix if kind == 'response' else '', text]))
                if ((kind in {"response", "greeting"} and text == self.pending_text)
                        or (kind == "recovery" and self.pending_text and text.endswith(self.pending_text))):
                    self.delivery.finish()
                    self.question_delivered = self.delivery.eligible
                self.event("voice_playback", phase="finished", kind=kind)
                if terminal_playback and final['playback'] == self.delivery.current:
                    final.update(finished=True, progress=perf_counter())
                    self.trace('terminal_playout_finished')
        except asyncio.CancelledError:
            if handle is not None and not getattr(handle, 'interrupted', False):
                try:
                    if hasattr(handle, 'interrupt'):
                        handle.interrupt(force=True)
                    else:
                        self.session.interrupt(force=True)
                except Exception:
                    pass
            raise
        except Exception:
            if terminal_playback and final['playback'] == self.delivery.current:
                final['failed'] = True
                self.event('voice_health', status='terminal_output_failed')
            raise
        finally:
            if playback_id == (self.delivery.current or {}).get('playback_id'):
                self.playback, self.handle = None, None
                self.arm_answer_wait()

    def on_playback_started(self, playback_id=None):
        if playback_id and playback_id != (self.delivery.current or {}).get('playback_id'):
            return
        if self.playback is None:
            return
        if self.playback_started_event:
            self.playback_started_event.set()
        self.last_output_progress = perf_counter()
        if self.terminal_delivery and self.terminal_delivery['playback'] == self.delivery.current:
            self.terminal_delivery['progress'] = self.last_output_progress
        self.event("voice_playback", phase="started", kind=self.playback, text=self.active_text)
        if self.current_turn is not None and self.response_origin is None and self.current_turn not in self.first_audio_turns:
            count_metric(self, 'voice_metric_missing')
        if self.current_turn is not None and self.response_origin is not None:
            elapsed = (perf_counter() - self.response_origin) * 1000
            if self.current_turn not in self.first_audio_turns:
                observe("voice_first_audio", elapsed)
                observe_metric(self, "voice_first_audio", elapsed)
                self.first_audio_turns.add(self.current_turn)
                self.event("voice_metric", stage="first_audio", value_ms=elapsed)
            if self.playback == "response" and self.current_turn not in self.useful_audio_turns:
                self.useful_audio_turns.add(self.current_turn)
                observe("voice_useful_audio", elapsed)
                observe_metric(self, "voice_useful_audio", elapsed)
                self.event("voice_metric", stage="useful_audio", value_ms=elapsed)

    def on_playback_progress(self, offset, duration, playback_id=None):
        if playback_id and playback_id != (self.delivery.current or {}).get('playback_id'):
            return
        self.last_output_progress = perf_counter()
        if self.terminal_delivery and self.terminal_delivery['playback'] == self.delivery.current:
            self.terminal_delivery['progress'] = self.last_output_progress
        self.event("voice_playback", phase="progress", kind=self.playback,
                   offset_seconds=offset, duration_seconds=duration)

    def on_playback_finished(self, interrupted, synchronized_transcript, playback_id=None):
        if playback_id and playback_id != (self.delivery.current or {}).get('playback_id'):
            return                                    # stale playout: never closes the current stop interval
        requested = getattr(self, 'interrupt_requested_at', None)
        if interrupted and requested is not None:
            observe_metric(self, 'voice_barge_in_stop', (perf_counter() - requested) * 1000)
        self.interrupt_requested_at = None
        if interrupted and self.playback in {"response", "recovery"} and synchronized_transcript is not None:
            self.played_text = ' '.join(filter(None, [self.played_prefix, synchronized_transcript]))
            if self.remaining_parts and self.remaining_parts[0]['kind'] == 'answer':
                text = self.remaining_parts[0]['text']
                if synchronized_transcript and text.startswith(synchronized_transcript):
                    remaining = text[len(synchronized_transcript):].strip()
                    if remaining:
                        self.remaining_parts[0]['text'] = remaining
                    else:
                        self.remaining_parts.pop(0)

    def arm_answer_wait(self):
        self.cancel(self.answer_task)
        if self.support_mode:
            if not self.closed and not self.user_speaking and not self.busy() and not self.final_parts and not self.partial:
                self.answer_task = self.spawn(self._support_idle())
            return
        if self.text_mode:
            return
        if (not self.closed and not self.terminal and not self.user_speaking
                and not self.busy() and not self.final_parts and not self.partial):
            self.answer_task = self.spawn(self._answer_wait())

    async def _answer_wait(self):
        await asyncio.sleep(settings.ANSWER_WAIT_SECONDS)
        if not self.user_speaking and not self.busy() and not self.closed:
            if self.resume_offer:
                self.answer_task = None
                await self.resume_choice_failed(silence=True)
                return
            self.reject_until_speech = False
            self.current_turn = await self.begin_turn()
            self.response_origin = perf_counter()
            self.response_end_unix_ms = None
            from src.services.utterance import RESUME_MESSAGE
            state = await self.bridge.call('voice_snapshot')
            if VoiceController.model_understanding(self):
                self.launch_process(RESUME_MESSAGE if state.get('resume_after_answer') else TIMEOUT_MESSAGE, self.current_turn,
                                    input_event='resume_prompt' if state.get('resume_after_answer') else 'timeout')
            else:
                self.launch_process(RESUME_MESSAGE if state.get('resume_after_answer') else TIMEOUT_MESSAGE, self.current_turn)

    async def aclose(self):
        self.closed = True
        for task in list(self.tasks):
            task.cancel()
        await asyncio.gather(*self.tasks, return_exceptions=True)
        await self.bridge.call('invalidate_voice_turn')
        from src.services.voice_cost_guard import close_session
        # The deadline watchdog and the job's shutdown callback both close the controller; the budget token
        # can be reset only once, so a second close must not raise and abort the remaining cleanup.
        token, self.session_budget_token = self.session_budget_token, None
        if token is not None:
            close_session(token)


class StaticVoiceAudio:
    """Bounded process-local PCM cache; never stores customer/address speech."""
    def __init__(self):
        self.audio = {}
        self.lock = asyncio.Lock()
        self.byte_count = 0

    def contains(self, text):
        return text in self.audio

    async def warm(self, tts, texts, rate=1.0):
        async with self.lock:
            for text in texts:
                key = text if rate == 1.0 else (text, rate)
                if key in self.audio:
                    continue
                if hasattr(tts, 'update_options'):
                    from livekit.plugins.azure.tts import ProsodyConfig
                    tts.update_options(prosody=ProsodyConfig(rate=rate))
                frames = []
                size = 0
                async with tts.synthesize(text) as stream:
                    async for event in stream:
                        frame = event.frame
                        data = bytes(frame.data)
                        size += len(data)
                        if size > 512 * 1024:
                            break
                        frames.append((data, frame.sample_rate, frame.num_channels, frame.samples_per_channel))
                    else:
                        if frames and len(self.audio) < 64 and self.byte_count + size <= 8 * 1024 * 1024:
                            self.audio[key] = tuple(frames)
                            self.byte_count += size

    async def frames(self, text):
        from livekit import rtc
        for data, rate, channels, samples in self.audio[text]:
            yield rtc.AudioFrame(data=data, sample_rate=rate, num_channels=channels, samples_per_channel=samples)
