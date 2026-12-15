/**
 * ParrotGo Voice AI - Phone Call Voice Assistant
 * LiveKit WebRTC Ultra-Low Latency Pipeline & Web Speech API Fallback
 */

(function () {
  'use strict';

  // Testing is opt-in through the dashboard's iframe URL.
  const testParams = new URLSearchParams(location.search);
  const testContext = testParams.has('test_run') ? {
    test_run: testParams.get('test_run'), test_case: testParams.get('test_case'),
  } : {};
  function testEvidence(type, data = {}) {
    if (!testContext.test_run || window.parent === window) return;
    window.parent.postMessage({source: 'parrotgo-test', ...testContext,
      event: {type, data: {...data, pipeline: state.pipelineMode, client_at: new Date().toISOString()}}}, location.origin);
  }
  window.addEventListener('error', e => testEvidence('error', {message: e.message}));
  window.addEventListener('unhandledrejection', e => testEvidence('error', {message: String(e.reason)}));

  // Application State
  const state = {
    sessionId: null,
    voiceReservation: null,
    heartbeatInterval: null,
    customerName: 'Anh Nam',
    customerPhone: '0912345678',
    pipelineMode: 'livekit', // 'livekit' or 'webspeech'
    lkRoom: null,            // LiveKit Room instance
    callActive: false,
    micMuted: false,
    speakerMuted: false,
    currentBotText: '',
    lastBotText: '',
    botFinishTimestamp: 0,
    mediaStream: null,
    callDurationSeconds: 0,
    timerInterval: null,
    recognition: null,
    isBotSpeaking: false,
    isUserSpeaking: false,
    isProcessing: false,
    isTerminal: false,
    bookingResult: null,
    answerWaitMs: 10000,
    endpointDelayMs: 1500,
    reactionStartedAt: null,
    speechGeneration: 0,
    ttsAbortController: null,
    speechParts: [],
    speechRate: 1.0,
    resumeAfterAnswer: false,
    questionResponseId: null,
    questionDelivered: false,
    speechHasQuestion: false,
    speechFailed: false,
    lkAgentState: 'initializing',
  };

  // DOM Elements Cache
  const els = {
    screenSetup: document.getElementById('screen-setup'),
    screenActiveCall: document.getElementById('screen-active-call'),
    inputName: document.getElementById('input-name'),
    inputPhone: document.getElementById('input-phone'),
    btnCallStart: document.getElementById('btn-call-start'),

    callerDisplayId: document.getElementById('caller-display-id'),
    callDuration: document.getElementById('call-duration'),
    callStatusBadge: document.getElementById('call-status-badge'),
    subtitleSpeaker: document.getElementById('subtitle-speaker'),
    subtitleText: document.getElementById('subtitle-text'),
    userSubtitleText: document.getElementById('user-subtitle-text'),

    btnMicToggle: document.getElementById('btn-mic-toggle'),
    micLabel: document.getElementById('mic-label'),
    btnSpeakerToggle: document.getElementById('btn-speaker-toggle'),
    speakerLabel: document.getElementById('speaker-label'),
    btnEndCall: document.getElementById('btn-end-call'),

    ttsAudioPlayer: document.getElementById('tts-audio-player'),
  };

  /* ==========================================================================
     1. CALL LIFECYCLE & TIMER
     ========================================================================== */
  function startCallTimer() {
    stopCallTimer();
    state.callDurationSeconds = 0;
    els.callDuration.textContent = '00:00';
    state.timerInterval = setInterval(() => {
      state.callDurationSeconds += 1;
      const mins = String(Math.floor(state.callDurationSeconds / 60)).padStart(2, '0');
      const secs = String(state.callDurationSeconds % 60).padStart(2, '0');
      els.callDuration.textContent = `${mins}:${secs}`;
    }, 1000);
  }

  function stopCallTimer() {
    if (state.timerInterval) {
      clearInterval(state.timerInterval);
      state.timerInterval = null;
    }
  }

  function setCallVisualState(mode, text) {
    els.screenActiveCall.classList.remove('speaking', 'listening', 'thinking');
    if (mode) {
      els.screenActiveCall.classList.add(mode);
    }
    if (text) {
      els.callStatusBadge.textContent = text;
    }
  }

  /* ==========================================================================
     2. START CALL DISPATCHER
     ========================================================================== */
  let startingCall = false;
  async function submitCall(event) {
    event.preventDefault();
    if (startingCall || state.callActive) return;
    startingCall = true;
    els.btnCallStart.disabled = true;
    const form = document.getElementById('call-setup-form');
    form.setAttribute('aria-busy', 'true');
    els.inputName.readOnly = els.inputPhone.readOnly = true;
    document.getElementById('call-start-label').textContent = 'Đang chuẩn bị…';
    try {
      await cancelVoiceReservation();
      const contact = await window.pgPrepareCall();
      if (contact) await startCall(contact);
    } catch (error) {
      const node = document.getElementById('call-error');
      node.textContent = error.message;
      node.hidden = false;
      node.focus();
    } finally {
      startingCall = false;
      els.btnCallStart.disabled = false;
      form.setAttribute('aria-busy', 'false');
      els.inputName.readOnly = els.inputPhone.readOnly = false;
      document.getElementById('call-start-label').textContent = 'Bắt đầu cuộc gọi';
    }
  }
  async function startCall({name, phone}) {
    if (state.callActive) return;
    document.querySelectorAll('#resume-choice, #voice-support').forEach(element => element.remove());
    const callError = document.getElementById('call-error');
    if (callError) callError.hidden = true;
    const pipeline = 'livekit';

    state.customerName = name;
    state.customerPhone = phone;
    state.isTerminal = false;
    state.bookingResult = null;
    document.getElementById('booking-result').hidden = true;
    state.speechRate = 1.0;
    state.speechParts = [];
    state.resumeAfterAnswer = false;
    state.questionResponseId = null;
    state.questionDelivered = false;
    els.userSubtitleText.textContent = "Chưa có lời nói.";
    state.pipelineMode = pipeline;
    state.callActive = true;
    state.callCancelled = false;
    window.pgCallActive = true;
    testEvidence('call_start', {requested_pipeline: pipeline});
    state.micMuted = false;
    state.textOnly = false;
    document.getElementById('mic-text-fallback').hidden = true;
    document.getElementById('customer-text-form').hidden = !state.micMuted;
    window.pgTextOpen = state.micMuted;
    document.getElementById('toggle-text')?.setAttribute('aria-expanded', String(state.micMuted));
    els.btnMicToggle.classList.toggle('active', !state.micMuted);
    els.micLabel.textContent = state.micMuted ? 'Micro Tắt' : 'Micro Bật';
    state.speakerMuted = false;
    state.lkAgentState = 'initializing';

    // Capture setup geometry before hiding it; the overlay shares viewport coordinates.
    const setupRect = els.screenSetup.getBoundingClientRect();
    // Switch screen to Active Call
    els.screenSetup.style.display = 'none';
    els.screenActiveCall.style.display = 'flex';
    if (els.screenSetup.animate && !window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      // An independent visual copy lets requests proceed without waiting for animation.
      const outgoing = els.screenSetup.cloneNode(true);
      outgoing.removeAttribute('id');
      outgoing.querySelectorAll('[id]').forEach(node => node.removeAttribute('id'));
      outgoing.setAttribute('aria-hidden', 'true');
      outgoing.inert = true;
      outgoing.className = 'screen setup-screen call-outgoing';
      outgoing.style.display = 'flex';
      Object.assign(outgoing.style, {left:`${setupRect.left}px`, top:`${setupRect.top}px`, width:`${setupRect.width}px`, height:`${setupRect.height}px`});
      document.querySelector('.call-container').append(outgoing);
      outgoing.animate([{opacity:1, transform:'scale(1)'}, {opacity:0, transform:'scale(.98)'}], {duration:420, easing:'ease-in-out'}).finished.catch(() => {}).finally(() => outgoing.remove());
      els.screenActiveCall.animate([{opacity:0, transform:'translateY(12px)'}, {opacity:1, transform:'translateY(0)'}], {duration:480, easing:'cubic-bezier(.22,.61,.36,1)'});
    }
    document.getElementById('call-status-badge').setAttribute('tabindex', '-1');
    document.getElementById('call-status-badge').focus({preventScroll:true});

    els.callerDisplayId.textContent = `${name} (${phone}) • Tổng đài ParrotGo`;
    els.subtitleSpeaker.textContent = 'ParrotGo:';
    els.subtitleText.textContent = 'Đang kết nối tổng đài...';
    setCallVisualState('thinking', 'Đang kết nối...');

    startCallTimer();

    if (pipeline === 'livekit') {
      try {
        await startLiveKitCall({ name, phone });
      } catch (err) {
        if (!state.callActive && state.callCancelled) return;
        if (err.status === 401) window.pgAccount = null;
        if (['TimeoutError','AbortError'].includes(err.name)) err = new Error('Kết nối quá lâu. Vui lòng thử lại.');
        await cancelVoiceReservation().catch(() => {});
        endCall('connection-lost');
        els.screenActiveCall.style.display = 'none';
        els.screenSetup.style.display = 'flex';
        if (callError) {
          callError.textContent = err.message;
          callError.hidden = false;
          callError.focus();
        } else alert(err.message);
        return;
      }
    } else {
      await startWebSpeechCall({ name, phone });
    }
  }

  /* ==========================================================================
     3. LIVEKIT WEBRTC PIPELINE (ULTRA-LOW LATENCY STREAMING)
     ========================================================================== */
  let microphoneUpdate = Promise.resolve();
  window.addEventListener('parrotgo:callback-connected', event => {
    state.lkRoom = event.detail.room;
    state.callActive = true;
    window.pgCallActive = true;
    state.pipelineMode = 'livekit';
    state.isTerminal = false;
    state.micMuted = !state.lkRoom.localParticipant.isMicrophoneEnabled;
    els.screenSetup.style.display = 'none';
    els.screenActiveCall.style.display = 'flex';
    els.callerDisplayId.textContent = window.pgAccount?.name || 'Quý khách';
    els.btnMicToggle.classList.toggle('active', !state.micMuted);
    els.micLabel.textContent = state.micMuted ? 'Micro Tắt' : 'Micro Bật';
    setCallVisualState('listening', 'Tổng đài viên đang hỗ trợ');
    startCallTimer();
  });
  window.addEventListener('parrotgo:callback-ended', event => {
    if (state.callActive && state.lkRoom === event.detail.room) endCall();
  });
  window.addEventListener('parrotgo:lifecycle', async event => {
    state.dashboardLifecycle = event.detail.lifecycle;
    if (['waiting','connecting','operator','reconnecting'].includes(state.dashboardLifecycle)) {
      state.isTerminal = false;
      await syncLiveKitMicrophone();
    } else if (state.dashboardLifecycle === 'ended' && state.lkRoom) {
      state.isTerminal = true;
      await syncLiveKitMicrophone();
      await state.lkRoom.disconnect();
    }
  });

  function syncLiveKitMicrophone() {
    const room = state.lkRoom;
    microphoneUpdate = microphoneUpdate.catch(() => {}).then(async () => {
      if (!room || state.lkRoom !== room || !state.callActive) return;
      const enabled = !state.micMuted && !state.textOnly && !state.isTerminal;
      let expired=false, timer;
      const opening=room.localParticipant.setMicrophoneEnabled(enabled);
      opening.then(async () => {
        // A permission prompt may finish after timeout, hangup or another call.
        if (enabled && (expired || state.lkRoom!==room || !state.callActive)) await room.localParticipant.setMicrophoneEnabled(false);
      }).catch(()=>{});
      try {
        await Promise.race([opening,new Promise((_,reject)=>{timer=setTimeout(()=>{expired=true;reject(new Error('Micro timeout'));},15000);})]);
      } finally { clearTimeout(timer); }
      if (state.lkRoom!==room || !state.callActive) return;
      room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({type:'input_mode',typed:!enabled})), {reliable:true}).catch(() => {});
      if (enabled && !audioCtx && state.lkRoom === room && state.callActive) {
        const publication = Array.from(room.localParticipant.audioTrackPublications.values())[0];
        const track = publication && publication.track && publication.track.mediaStreamTrack;
        if (track) setupAudioVisualizer(new MediaStream([track]));
      }
      document.getElementById('mic-text-fallback').hidden = true;
    }).catch(e => {
      if (state.lkRoom!==room || !state.callActive) return;
      state.micMuted = true;
      els.btnMicToggle.classList.remove('active');
      els.micLabel.textContent = 'Micro Tắt';
      updateSubtitle('Lỗi Micro', 'Không mở được micro. Cấp quyền rồi bấm Micro để thử lại, hoặc dùng Nhập chữ.');
      setCallVisualState('listening', 'Micro chưa sẵn sàng · Có thể nhập chữ');
      document.getElementById('mic-text-fallback').hidden = false;
    });
    return microphoneUpdate;
  }

  async function liveKitTokenError(response) {
    const body = await response.json().catch(() => ({}));
    const fallback = {
      401: 'Thông tin liên hệ đã hết hạn. Vui lòng bấm bắt đầu để thử lại.',
      403: 'Không thể bắt đầu cuộc gọi. Hãy kiểm tra thông tin liên hệ hoặc tải lại trang.',
      422: 'Thông tin cuộc gọi chưa hợp lệ. Vui lòng kiểm tra hồ sơ.',
      429: 'Tổng đài đang đủ phiên phục vụ. Vui lòng thử lại sau.',
      503: 'Tổng đài đang bảo trì hoặc chưa sẵn sàng. Vui lòng thử lại sau.',
    };
    const detail = response.status === 401 ? fallback[401] : (typeof body.detail === 'string' ? body.detail : body.detail?.message || fallback[response.status]);
    const error = new Error(`${detail || 'Không thể cấp kết nối LiveKit. Vui lòng thử lại sau.'} (HTTP ${response.status})`);
    error.status = response.status;
    return error;
  }

  async function startLiveKitCall({ name, phone }) {
    if (!window.LivekitClient) {
      throw new Error('Thư viện LiveKit Client chưa sẵn sàng.');
    }

    const res = await fetch('/api/livekit/token', {
      signal: AbortSignal.timeout(15000),
      method: 'POST',
      headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': window.pgAccount?.csrf || '', 'X-Customer-Request': '1' },
      body: JSON.stringify({ name, phone, start_typed:state.micMuted, ...testContext }),
    });

    if (!res.ok) {
      throw await liveKitTokenError(res);
    }

    const data = await res.json();
    state.voiceReservation = data.room_name;
    if (!state.callActive) {
      await cancelVoiceReservation();
      return;
    }
    if (data.access_token) window.dispatchEvent(new CustomEvent('parrotgo:call-created', {detail: data}));
    console.log('🚀 [LiveKit] Kết nối phòng:', data.room_name, 'tại', data.url);

    const room = new window.LivekitClient.Room({
      adaptiveStream: true,
      dynacast: true,
      audioCaptureDefaults: {
        autoGainControl: true,
        echoCancellation: true,
        noiseSuppression: true,
      },
    });

    state.lkRoom = room;
    state.lkEventSequence = 0;
    state.lkPlayback = null;
    state.lkSubtitleTurn = null;
    state.lkClockPings = new Map();
    state.lkClock = null;

    // Khi Agent LiveKit gửi Audio Track về -> Phát trực tiếp với độ trễ cực thấp
    room.on(window.LivekitClient.RoomEvent.TrackSubscribed, (track, publication, participant) => {
      if (track.kind === window.LivekitClient.Track.Kind.Audio) {
        console.log('🔊 [LiveKit] Nhận Audio Track từ:', participant.identity);
        let audioEl = document.getElementById('lk-remote-audio');
        if (!audioEl) {
          audioEl = track.attach();
          audioEl.id = 'lk-remote-audio';
          audioEl.autoplay = true;
          audioEl.style.display = 'none';
          document.body.appendChild(audioEl);
        } else {
          track.attach(audioEl);
        }
        audioEl.muted = state.speakerMuted;
        audioEl.play().then(() => reportVoiceOutput()).catch(e => {
          reportVoiceOutput(false);
          console.warn('Audio play autoplay policy:', e);
        });
        audioEl.onplaying = () => { reportVoiceOutput(); testEvidence('voice_metric', {
          stage: 'browser_stream_playing', browser_time_ms: performance.now(),
        }); };
        audioEl.onpause = audioEl.onerror = () => reportVoiceOutput(false);
        track.mediaStreamTrack.addEventListener('ended', () => reportVoiceOutput(false));
        setupRemoteVoiceMeter(track.mediaStreamTrack);
        setCallVisualState('speaking', 'ParrotGo đang nói...');
      }
    });

    // Lắng nghe người nói để cập nhật hiệu ứng hình ảnh
    room.on(window.LivekitClient.RoomEvent.TrackUnsubscribed, () => reportVoiceOutput(false));
    room.on(window.LivekitClient.RoomEvent.Reconnecting, () => reportVoiceOutput(false));
    room.on(window.LivekitClient.RoomEvent.ActiveSpeakersChanged, (speakers) => {
      if (!state.callActive || state.isTerminal) return;
      const isAgentSpeaking = speakers.some(s => s.identity !== room.localParticipant.identity);
      const isUserSpeaking = speakers.some(s => s.identity === room.localParticipant.identity);

      if (isUserSpeaking && !state.micMuted) {
        setCallVisualState('listening', 'Đang nghe bạn nói...');
      } else if (isAgentSpeaking) {
        setCallVisualState('speaking', 'ParrotGo đang nói...');
      } else {
        setCallVisualState('listening', 'Đang nghe bạn nói...');
      }
    });

    // Nhận phụ đề realtime và cập nhật trạng thái từ Agent
    room.on(window.LivekitClient.RoomEvent.DataReceived, (payload, participant) => {
      try {
        const text = new TextDecoder().decode(payload);
        const event = JSON.parse(text);
        if (state.lkRoom !== room || !state.callActive) return;
        if (participant && participant.identity === room.localParticipant.identity) return;
        // Reliable channel messages may be published by concurrent tasks.
        if (event.type !== 'booking_result' && event.sequence && event.sequence <= (state.lkEventSequence || 0)) return;
        if (event.sequence) state.lkEventSequence = Math.max(event.sequence, state.lkEventSequence || 0);
        testEvidence(event.type || 'livekit_event', event);
        if (event.type === 'booking_result') {
          if (saveBookingResult(event) || event.booking_status === 'canceled') {
            room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({
              type: 'booking_result_ack', result_id: event.result_id, booking_reference: event.booking_reference,
            })), {reliable: true}).catch(() => {});
          }
          return;
        }
        if (event.type === 'voice_health' && event.status === 'terminal_output_failed') {
          document.getElementById('booking-result-audio').textContent = 'Không phát được lời xác nhận. Kết quả đặt xe đã lưu ở đây.';
          return;
        }
        if (event.type === 'voice_clock_pong') {
          const sent = state.lkClockPings.get(event.id);
          if (sent) {
            const rtt = performance.now() - sent.monotonic;
            if (!state.lkClock || rtt < state.lkClock.rtt_ms) {
              state.lkClock = {rtt_ms: rtt,
                offset_ms: event.server_unix_ms - (sent.unix + rtt / 2)};
            }
            state.lkClockPings.delete(event.id);
          }
          return;
        }
        if (event.type === 'voice_control') {
          const audio = document.getElementById('lk-remote-audio');
          if (audio && (event.command === 'duck' || event.command === 'restore')) {
            clearInterval(state.lkVolumeRamp);
            const from = audio.volume;
            const started = performance.now();
            state.lkVolumeRamp = setInterval(() => {
              const progress = Math.min(1, (performance.now() - started) / 60);
              audio.volume = from + (event.gain - from) * progress;
              if (progress === 1) clearInterval(state.lkVolumeRamp);
            }, 15);
          }
          if (audio && event.command === 'interrupt') {
            clearInterval(state.lkVolumeRamp);
            audio.volume = 0;
          }
          return;
        }
        if (event.type === 'voice_playback') {
          if (event.phase === 'started') {
            const audio = document.getElementById('lk-remote-audio');
            if (audio && !state.speakerMuted && audio.volume < 1) {
              clearInterval(state.lkVolumeRamp);
              audio.volume = 1;
            }
          }
          state.lkPlayback = event;
          updateVoiceSubtitle(event);
          testEvidence('browser_voice_playback', {
            turn_id: event.turn_id, response_id: event.response_id,
            kind: event.kind, phase: event.phase, browser_time_ms: performance.now(),
            audio_current_time: document.getElementById('lk-remote-audio')?.currentTime,
          });
          if (event.phase === 'finished') reportVoiceOutput(undefined, event);
          return;
        }
        if (event.type === 'resume_offer') {
          document.getElementById('resume-choice')?.remove();
          return;
        }
        if (event.type === 'voice_health' && event.status === 'stt_stalled') {
          setCallVisualState('', 'Chưa nhận rõ âm thanh. Mình có thể nhập nội dung hoặc nhờ tổng đài viên.');
          if (!document.getElementById('voice-support')) {
            const support = document.createElement('button');
            support.id = 'voice-support';
            support.type = 'button';
            support.textContent = 'Nhờ tổng đài viên';
            support.onclick = () => room.localParticipant.publishData(new TextEncoder().encode(
              JSON.stringify({type: 'voice_support_choice', choice: 'operator'})), {reliable: true}).catch(() => {});
            els.btnSpeakerToggle.parentElement.appendChild(support);
          }
          return;
        }
        if (event.type === 'voice_health' && event.status === 'output_unavailable') {
          setCallVisualState('', 'Vui lòng bật loa hoặc tải lại trang. Mình cũng có thể nhập nội dung.');
          return;
        }
        if (event.type === 'resume_resolved') {
          document.getElementById('resume-choice')?.remove();
          return;
        }
        if (event.booking_state) {
          state.isTerminal = ['waiting','connecting','operator','reconnecting'].includes(state.dashboardLifecycle)
            ? false : Boolean(event.booking_state.is_terminal);
          if (state.isTerminal) syncLiveKitMicrophone();
        }
        if (event.type === 'user_transcript') {
          updateSubtitle('Bạn', event.text);
          return;
        }
        if (event.type === 'agent_state') {
          state.lkAgentState = event.state;
          state.isBotSpeaking = event.state === 'speaking';
          state.isProcessing = event.state === 'thinking';
          syncLiveKitMicrophone();
          if (state.isTerminal) {
            setCallVisualState('', 'Phiên đã kết thúc');
            return;
          }
          const modes = { thinking: ['thinking', 'Đang xử lý...'], speaking: ['speaking', 'ParrotGo đang nói...'], listening: ['listening', 'Đang nghe bạn nói...'] };
          const display = modes[event.state];
          if (display) setCallVisualState(...display);
          return;
        }
        if (event.type === 'bot_greeting') {
          updateSubtitle('ParrotGo', event.bot_response);
        } else if (event.type === 'turn_event') {
          if (event.user_message) updateSubtitle('Bạn', event.user_message);
          // Playback owns subtitle timing. Rendering the whole turn here
          // races fillers and multi-part audio.
        }
      } catch (e) {
        console.warn('Lỗi xử lý dữ liệu LiveKit:', e);
      }
    });

    room.on(window.LivekitClient.RoomEvent.Disconnected, () => {
      reportVoiceOutput(false);
      console.log('🚪 [LiveKit] Đã ngắt kết nối phòng');
      if (state.lkRoom === room && state.callActive && state.pipelineMode === 'livekit') {
        endCall('connection-lost');
      }
    });

    // Kết nối WebRTC vào LiveKit Server
    setCallVisualState('thinking', 'Đang kết nối phòng gọi…');
    await room.connect(data.url, data.token, {peerConnectionTimeout:15000, websocketTimeout:15000});
    if (state.lkRoom !== room || !state.callActive) {
      await room.disconnect();
      if (!state.callCancelled) throw new Error('Kết nối cuộc gọi đã bị ngắt. Vui lòng thử lại.');
      return;
    }
    await room.startAudio().catch(() => updateSubtitle('Hệ thống', 'Bấm Loa để cho phép phát âm thanh.'));
    if (state.lkRoom !== room || !state.callActive) return;
    for (let i = 0; i < 3; i++) {
      const id = `clock-${i}-${Date.now()}`;
      state.lkClockPings.set(id, {monotonic: performance.now(), unix: Date.now()});
      room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({
        type: 'voice_clock_ping', id,
      })), {reliable: true}).catch(() => state.lkClockPings.delete(id));
    }

    // Mở micro gửi lên tổng đài
    try {
      console.log('🎤 [LiveKit] Đang bật Micro thiết bị...');
      setCallVisualState('thinking', state.micMuted ? 'Đang chuẩn bị nhập chữ…' : 'Đang xin quyền micro…');
      await syncLiveKitMicrophone();
      console.log('✅ [LiveKit] Micro đã kích hoạt thành công!');
    } catch (micErr) {
      console.error('❌ [LiveKit] Không thể mở Micro:', micErr);
      updateSubtitle('Lỗi Micro', 'Vui lòng kiểm tra quyền truy cập Micro trên trình duyệt.');
    }

    if (state.lkRoom === room && state.callActive && state.lkAgentState === 'initializing' && !state.micMuted) {
      setCallVisualState('listening', 'Đã kết nối · Đang chờ tổng đài');
    }
  }

  /* ==========================================================================
     4. STANDARD WEB SPEECH API CALL (HTTP TURNS FALLBACK)
     ========================================================================== */
  async function startWebSpeechCall({ name, phone }) {
    // Thu âm chất lượng cao qua DSP của trình duyệt
    try {
      if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        state.mediaStream = await navigator.mediaDevices.getUserMedia({
          audio: {
            echoCancellation: { ideal: true },
            noiseSuppression: { ideal: true },
            autoGainControl: { ideal: true },
            channelCount: { ideal: 1 },
            sampleRate: { ideal: 48000 },
          },
        });
        setupAudioVisualizer(state.mediaStream);
      }
    } catch (e) {
      console.warn("Lưu ý về DSP Audio:", e);
    }

    try {
      const res = await fetch('/api/sessions', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': window.pgAccount?.csrf || '' },
        body: JSON.stringify({ name, phone, ...testContext }),
      });

      if (!res.ok) {
        const body = await res.json().catch(() => ({}));
        throw new Error(body.detail || 'Không thể kết nối máy chủ tổng đài.');
      }

      const data = await res.json();
      if (!state.callActive) {
        await fetch(`/api/sessions/${data.session_id}`, {method: 'DELETE', keepalive: true, headers: {'X-CSRF-Token': window.pgAccount?.csrf || ''}});
        return;
      }
      state.sessionId = data.session_id;
      state.heartbeatInterval = setInterval(async () => {
        if (!state.sessionId) return;
        try {
          const response = await fetch(`/api/sessions/${state.sessionId}/heartbeat`, {method: 'POST'});
          if (!response.ok) endCall();
        } catch (error) { console.warn('Session heartbeat:', error); }
      }, 30000);
      state.answerWaitMs = (data.answer_wait_seconds || 10) * 1000;
      state.endpointDelayMs = data.endpoint_delay_ms || 1500;

      updateSubtitle('ParrotGo', data.greeting);
      speakBotResponse(data.greeting);

    } catch (err) {
      endCall();
      alert(err.message);
      updateSubtitle('Hệ thống', 'Lỗi kết nối cuộc gọi: ' + err.message);
      setCallVisualState('', 'Lỗi kết nối');
    }
  }

  /* ==========================================================================
     5. AUDIO VISUALIZER (Thước đo âm lượng Micro)
     ========================================================================== */
  let audioCtx = null;
  let analyser = null;
  let animFrameId = null;
  let remoteVoiceMeter = null;

  function setupRemoteVoiceMeter(track) {
    if (remoteVoiceMeter) remoteVoiceMeter.close();
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    if (!AudioCtx || !track) return;
    try {
      const ctx = new AudioCtx();
      const source = ctx.createMediaStreamSource(new MediaStream([track]));
      const meter = ctx.createAnalyser();
      meter.fftSize = 256;
      source.connect(meter);
      const samples = new Float32Array(meter.fftSize);
      let timer = null;
      let wasSilent = true;
      let measured = null;
      const usefulMeasured = new Set();
      remoteVoiceMeter = {close() { clearTimeout(timer); source.disconnect(); ctx.close(); }};
      function sample() {
        if (!state.callActive) return;
        meter.getFloatTimeDomainData(samples);
        const rms = Math.sqrt(samples.reduce((sum, x) => sum + x * x, 0) / samples.length);
        const silent = rms < 0.003;
        const playback = state.lkPlayback;
        const playbackKey = playback?.playback_id || playback?.response_id;
        if (!silent && wasSilent && playbackKey && measured !== playbackKey
            && !state.speakerMuted) {
          measured = playbackKey;
          const clock = state.lkClock;
          const elapsed = clock && playback.speech_end_unix_ms
            ? Date.now() + clock.offset_ms - playback.speech_end_unix_ms : null;
          testEvidence('voice_metric', {stage: 'browser_audio_detected',
            turn_id: playback.turn_id, response_id: playback.response_id, kind: playback.kind,
            value_ms: elapsed, clock_uncertainty_ms: clock ? clock.rtt_ms / 2 : null,
            browser_time_ms: performance.now()});
          if (playback.kind === 'response' && !usefulMeasured.has(playback.turn_id)) {
            usefulMeasured.add(playback.turn_id);
            testEvidence('voice_metric', {stage:'browser_useful_audio', turn_id:playback.turn_id,
              response_id:playback.response_id, playback_id:playback.playback_id, value_ms:elapsed,
              clock_uncertainty_ms:clock ? clock.rtt_ms / 2 : null});
          }
          console.debug('browser_audio_detected', playback.kind, elapsed);
        }
        wasSilent = silent;
        timer = setTimeout(sample, 20);
      }
      ctx.resume().then(sample).catch(() => {});
    } catch (error) { console.debug('Voice meter unavailable:', error); }
  }

  function setupAudioVisualizer(stream) {
    try {
      const AudioCtxClass = window.AudioContext || window.webkitAudioContext;
      if (!AudioCtxClass) return;
      audioCtx = new AudioCtxClass();
      const source = audioCtx.createMediaStreamSource(stream);
      analyser = audioCtx.createAnalyser();
      analyser.fftSize = 64;
      analyser.smoothingTimeConstant = 0.8;
      source.connect(analyser);

      const dataArray = new Uint8Array(analyser.frequencyBinCount);
      const avatarEl = document.querySelector('.caller-avatar');

      function renderFrame() {
        if (!state.callActive) return;
        analyser.getByteFrequencyData(dataArray);
        let sum = 0;
        for (let i = 0; i < dataArray.length; i++) {
          sum += dataArray[i];
        }
        const avg = sum / dataArray.length;

        if (avg > 15 && !state.isBotSpeaking && !state.micMuted) {
          const scale = 1 + Math.min(avg / 280, 0.2);
          if (avatarEl) avatarEl.style.transform = `scale(${scale})`;
        } else {
          if (avatarEl) avatarEl.style.transform = 'scale(1)';
        }
        animFrameId = requestAnimationFrame(renderFrame);
      }
      renderFrame();
    } catch (e) {
      console.warn("Audio visualizer setup:", e);
    }
  }

  function teardownAudioVisualizer() {
    if (animFrameId) {
      cancelAnimationFrame(animFrameId);
      animFrameId = null;
    }
    if (audioCtx) {
      audioCtx.close().catch(() => {});
      audioCtx = null;
    }
    const avatarEl = document.querySelector('.caller-avatar');
    if (avatarEl) avatarEl.style.transform = 'scale(1)';
  }

  /* ==========================================================================
     6. END CALL
     ========================================================================== */
  let reservationCleanup = null;
  async function cancelVoiceReservation() {
    if (reservationCleanup) return reservationCleanup;
    if (state.voiceReservation) {
      const roomName = state.voiceReservation;
      reservationCleanup = (async () => {
        const deadline = Date.now() + 15000;
        for (;;) {
          const response = await fetch(`/api/livekit/reservations/${roomName}`, {method:'DELETE', keepalive:true, signal:AbortSignal.timeout(5000), headers:{'X-CSRF-Token':window.pgAccount?.csrf || ''}});
          if (!response.ok) throw new Error('Chưa kết thúc được cuộc gọi trước. Vui lòng thử lại.');
          const result = await response.json();
          if (result.released !== false) break;
          if (Date.now() >= deadline) throw new Error('Cuộc gọi trước đang kết thúc. Vui lòng thử lại sau giây lát.');
          await new Promise(resolve => setTimeout(resolve, 250));
        }
        if (state.voiceReservation === roomName) state.voiceReservation = null;
      })();
      try { await reservationCleanup; }
      finally { reservationCleanup = null; }
    }
  }

  function saveBookingResult(result) {
    // Customers only ever see and copy the PG reference; the internal booking UUID never reaches the page.
    if (result.booking_status !== 'booked' || typeof result.booking_reference !== 'string' || !/^PG-[0-9A-F]{12}$/.test(result.booking_reference)) return false;
    state.bookingResult = {booking_reference: result.booking_reference, text: result.text || 'Yêu cầu đặt xe đã được lưu thành công.'};
    document.getElementById('booking-result-id').textContent = state.bookingResult.booking_reference;
    document.getElementById('booking-result-text').textContent = state.bookingResult.text;
    document.getElementById('booking-result-audio').textContent = '';
    document.getElementById('booking-result').hidden = false;
    return true;
  }

  function endCall(reason) {
    state.callCancelled = reason !== 'connection-lost';
    document.querySelectorAll('#resume-choice, #voice-support').forEach(element => element.remove());
    clearInterval(state.lkVolumeRamp);
    if (remoteVoiceMeter) remoteVoiceMeter.close();
    remoteVoiceMeter = null;
    cancelVoiceReservation().catch(() => {});
    clearInterval(state.heartbeatInterval);
    state.heartbeatInterval = null;
    testEvidence('call_end', {session_id: state.sessionId, duration_seconds: state.callDurationSeconds});
    state.callActive = false;
    window.pgCallActive = false;
    stopCallTimer();
    stopBotSpeaking();
    stopListening();
    teardownAudioVisualizer();

    // Dọn dẹp LiveKit Room nếu đang chạy
    if (state.lkRoom) {
      try {
        state.lkRoom.disconnect();
      } catch (e) {}
      state.lkRoom = null;
    }

    const remoteAudio = document.getElementById('lk-remote-audio');
    if (remoteAudio) {
      remoteAudio.remove();
    }

    if (state.mediaStream) {
      state.mediaStream.getTracks().forEach((track) => track.stop());
      state.mediaStream = null;
    }

    if (state.sessionId) {
      fetch(`/api/sessions/${state.sessionId}`, { method: 'DELETE', keepalive: true }).catch(() => {});
      state.sessionId = null;
    }

    setCallVisualState('', 'Đã kết thúc');

    setTimeout(() => {
      if (state.callActive) return;
      els.screenActiveCall.style.display = 'none';
      els.screenSetup.style.display = state.bookingResult ? 'none' : 'flex';
    }, 400);
  }

  /* ==========================================================================
     7. BOT SPEECH (TTS) CHO CHẾ ĐỘ WEB SPEECH
     ========================================================================== */
  function speakBotResponse(text, plan = []) {
    state.speechHasQuestion = plan.some(part => part.kind === 'question');
    state.speechFailed = state.speakerMuted;
    state.speechParts = plan.length ? plan.map(part => part.text).filter(Boolean) : [text];
    return speakSpeechPart(state.speechParts.shift());
  }

  async function speakSpeechPart(text) {
    if (!state.callActive) return;

    stopListening();
    const generation = ++state.speechGeneration;
    if (state.ttsAbortController) state.ttsAbortController.abort();
    state.ttsAbortController = new AbortController();
    state.isBotSpeaking = true;
    setCallVisualState('speaking', 'ParrotGo đang nói — chờ nói xong để trả lời');

    if (state.speakerMuted) {
      setTimeout(() => {
        if (generation === state.speechGeneration) onBotFinishSpeaking();
      }, 1500);
      return;
    }

    try {
      const res = await fetch('/api/tts/tickets', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': window.pgAccount?.csrf || '' },
        body: JSON.stringify({ text, voice: 'vi-VN-HoaiMyNeural', speech_rate: state.speechRate }),
        signal: state.ttsAbortController.signal,
      });

      if (res.ok) {
        const ticket = await res.json();
        if (!state.callActive || generation !== state.speechGeneration) return;
        els.ttsAudioPlayer.src = ticket.audio_url;
        els.ttsAudioPlayer.onplaying = () => {
          if (state.reactionStartedAt !== null) {
            testEvidence('voice_metric', {stage: 'browser_audio_playing', value_ms: Math.round(performance.now() - state.reactionStartedAt)});
            console.debug('voice_response_start_ms', Math.round(performance.now() - state.reactionStartedAt));
            state.reactionStartedAt = null;
          }
        };

        els.ttsAudioPlayer.onended = () => {
          if (generation === state.speechGeneration) onBotFinishSpeaking();
        };

        els.ttsAudioPlayer.onerror = () => {
          if (state.callActive && generation === state.speechGeneration) speakWithBrowser(text);
        };

        await els.ttsAudioPlayer.play();
        return;
      }
    } catch (e) {
      if (e.name === 'AbortError' || generation !== state.speechGeneration || !state.callActive) return;
    }

    if (state.callActive && generation === state.speechGeneration) speakWithBrowser(text);
  }

  function speakWithBrowser(text) {
    if (!('speechSynthesis' in window)) {
      state.speechFailed = true;
      onBotFinishSpeaking();
      return;
    }

    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text);
    utterance.lang = 'vi-VN';
    utterance.rate = 1.05 * state.speechRate;

    const voices = window.speechSynthesis.getVoices();
    const viVoice = voices.find(v => v.lang.includes('vi') || v.lang.includes('VI'));
    if (viVoice) {
      utterance.voice = viVoice;
    }

    const generation = state.speechGeneration;
    utterance.onend = () => { if (generation === state.speechGeneration) onBotFinishSpeaking(); };
    utterance.onerror = () => {
      if (generation === state.speechGeneration) {
        state.speechFailed = true;
        state.speechParts = [];
        onBotFinishSpeaking();
      }
    };
    window.speechSynthesis.speak(utterance);
  }

  function onBotFinishSpeaking() {
    if (state.callActive && state.speechParts.length) {
      speakSpeechPart(state.speechParts.shift());
      return;
    }
    state.isBotSpeaking = false;
    if (state.speechHasQuestion && !state.speechFailed) state.questionDelivered = true;
    if (state.callActive && state.isTerminal) { endCall(); return; }
    if (!state.callActive || state.isTerminal) return;

    setTimeout(() => {
      if (!state.callActive || state.isBotSpeaking || state.isProcessing) return;
      if (!state.micMuted) {
        startListening();
        setCallVisualState('listening', 'Đang nghe bạn nói...');
      } else {
        setCallVisualState('', 'Micro đang tắt');
      }
    }, 300);
  }

  function stopBotSpeaking() {
    state.questionDelivered = false;
    state.speechParts = [];
    ++state.speechGeneration;
    if (state.ttsAbortController) state.ttsAbortController.abort();
    state.ttsAbortController = null;
    state.isBotSpeaking = false;
    if (els.ttsAudioPlayer) {
      els.ttsAudioPlayer.onended = null;
      els.ttsAudioPlayer.onerror = null;
      els.ttsAudioPlayer.onplaying = null;
      els.ttsAudioPlayer.pause();
      els.ttsAudioPlayer.removeAttribute('src');
      els.ttsAudioPlayer.load();
    }
    if ('speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  }

  /* ==========================================================================
     8. SPEECH RECOGNITION (STT) CHO CHẾ ĐỘ WEB SPEECH
     ========================================================================== */
  let silenceTimer = null;
  let accumulatedFinal = '';
  let answerTimer = null;

  function cancelAnswerTimeout() {
    if (answerTimer) clearTimeout(answerTimer);
    answerTimer = null;
  }

  function armAnswerTimeout() {
    if (answerTimer || !state.callActive || state.isTerminal || state.micMuted || state.isProcessing || state.isBotSpeaking || state.pipelineMode === 'livekit') return;
    answerTimer = setTimeout(() => {
      answerTimer = null;
      if (!state.callActive || state.isTerminal || state.isProcessing || state.isBotSpeaking || state.micMuted) return;
      sendUtteranceToBot(state.resumeAfterAnswer ? '[Tiếp tục câu hỏi đang chờ]' : '[Không có phản hồi trong 10 giây]');
    }, state.answerWaitMs);
  }


  function resetSilenceTimer() {
    if (silenceTimer) {
      clearTimeout(silenceTimer);
      silenceTimer = null;
    }
  }

  function scheduleCommitUtterance(delayMs = state.endpointDelayMs) {
    resetSilenceTimer();
    silenceTimer = setTimeout(() => {
      commitCurrentUtterance();
    }, delayMs);
  }

  function commitCurrentUtterance() {
    resetSilenceTimer();
    const text = accumulatedFinal.trim();
    if (!text || state.isBotSpeaking || state.isProcessing || !state.callActive) {
      accumulatedFinal = '';
      return;
    }
    accumulatedFinal = '';
    stopListening();
    sendUtteranceToBot(text);
  }

  function initSpeechRecognition() {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) return null;

    const recognition = new SpeechRecognition();
    recognition.lang = 'vi-VN';
    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onstart = () => {
      armAnswerTimeout();
      state.isUserSpeaking = true;
      if (!state.isBotSpeaking && !state.isProcessing) {
        setCallVisualState('listening', 'Đang nghe bạn nói...');
      }
    };

    recognition.onspeechstart = () => { cancelAnswerTimeout(); };

    recognition.onresult = (event) => {
      if (state.isBotSpeaking || state.isProcessing) return;

      cancelAnswerTimeout();
      let interim = '';
      for (let i = event.resultIndex; i < event.results.length; ++i) {
        if (event.results[i].isFinal) {
          const piece = event.results[i][0].transcript.trim();
          if (piece) {
            accumulatedFinal = (accumulatedFinal + ' ' + piece).trim();
          }
        } else {
          interim += event.results[i][0].transcript;
        }
      }

      const liveText = (accumulatedFinal + ' ' + interim).trim();
      if (!liveText) return;

      updateSubtitle('Bạn', liveText);
      // Do not commit while a newer partial transcript is still arriving.
      if (interim.trim()) resetSilenceTimer();
      else scheduleCommitUtterance();
    };

    recognition.onerror = (event) => {
      testEvidence('speech_error', {error: event.error});
      if (event.error !== 'no-speech') {
        console.warn('Speech error:', event.error);
      }
    };

    recognition.onend = () => {
      state.isUserSpeaking = false;
      if (accumulatedFinal.trim() && !silenceTimer && !state.isBotSpeaking && !state.isProcessing) {
        scheduleCommitUtterance();
      }
      if (state.callActive && !state.isTerminal && !state.isBotSpeaking && !state.isProcessing && !state.micMuted && state.pipelineMode !== 'livekit') {
        setTimeout(() => {
          if (state.callActive && !state.isTerminal && !state.isBotSpeaking && !state.isProcessing && !state.micMuted) {
            try { recognition.start(); } catch (e) {}
          }
        }, 150);
      }
    };

    return recognition;
  }

  function startListening() {
    if (!state.callActive || state.isTerminal || state.micMuted || state.isProcessing || state.isBotSpeaking || state.pipelineMode === 'livekit') return;

    accumulatedFinal = '';
    resetSilenceTimer();

    if (!state.recognition) {
      state.recognition = initSpeechRecognition();
    }

    if (!state.recognition) {
      updateSubtitle('Lưu ý', 'Trình duyệt không hỗ trợ Web Speech API. Vui lòng sử dụng Chrome/Edge.');
      return;
    }

    try {
      state.recognition.start();
    } catch (e) {}
  }

  function stopListening() {
    cancelAnswerTimeout();
    resetSilenceTimer();
    accumulatedFinal = '';
    if (state.recognition) {
      try {
        state.recognition.stop();
      } catch (e) {}
    }
  }

  async function sendUtteranceToBot(message) {
    if (!state.callActive || !state.sessionId) return;
    state.reactionStartedAt = performance.now();

    state.isProcessing = true;
    stopListening();
    setCallVisualState('thinking', 'ParrotGo đang xử lý...');

    try {
      const res = await fetch(`/api/sessions/${state.sessionId}/turns`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json', 'X-CSRF-Token': window.pgAccount?.csrf || '' },
        body: JSON.stringify({ message,
          ...(state.questionResponseId ? {heard_response_id: state.questionResponseId, question_delivered: state.questionDelivered} : {}),
        }),
      });

      if (!res.ok) {
        throw new Error('Lỗi phản hồi từ tổng đài');
      }

      const data = await res.json();
      state.isProcessing = false;
      state.endpointDelayMs = data.endpoint_delay_ms || 1500;
      state.isTerminal = Boolean(data.is_terminal);
      if (state.isTerminal) saveBookingResult({...data.booking_state, text: data.bot_response});
      state.speechRate = data.speech_rate || 1.0;
      state.resumeAfterAnswer = Boolean(data.resume_after_answer);
      if (data.question_response_id !== state.questionResponseId) state.questionDelivered = false;
      state.questionResponseId = data.question_response_id || null;

      testEvidence('http_turn', data);
      updateSubtitle('ParrotGo', data.bot_response);
      speakBotResponse(data.bot_response, data.response_plan || []);

    } catch (err) {
      state.isProcessing = false;
      const errorMsg = 'Dạ em chưa nghe rõ, mình nói lại giúp em nhé ạ.';
      updateSubtitle('ParrotGo', errorMsg);
      speakBotResponse(errorMsg);
    }
  }

  /* ==========================================================================
     9. UI HELPERS & EVENT LISTENERS
     ========================================================================== */
  function updateVoiceSubtitle(event) {
    if (!state.lkSubtitleTurn || state.lkSubtitleTurn.id !== event.turn_id) {
      state.lkSubtitleTurn = {id: event.turn_id, filler: '', fillerId: null, fillerStarted: false, responseId: null};
    }
    const turn = state.lkSubtitleTurn;
    if (event.kind === 'filler') {
      if (event.phase === 'scheduled') {
        turn.filler = event.text || '';
        turn.fillerId = event.response_id;
        turn.fillerStarted = false;
      } else if (event.phase === 'started' && event.response_id === turn.fillerId) {
        turn.fillerStarted = true;
      }
    }
    if (event.phase !== 'scheduled') return;
    turn.responseId = event.response_id;
    const prefix = event.kind === 'response' && turn.fillerStarted ? turn.filler : '';
    updateSubtitle('ParrotGo', [prefix, event.text].filter(Boolean).join(' '));
  }

  function updateSubtitle(speaker, text) {
    testEvidence('subtitle', {speaker, text});
    if (speaker === 'Bạn') {
      if (text !== '[Không có phản hồi trong 10 giây]') els.userSubtitleText.textContent = text;
      return;
    }
    els.subtitleSpeaker.textContent = speaker + ':';
    els.subtitleText.textContent = text;
  }

  window.addEventListener('pagehide', () => { if (state.callActive) endCall(); });

  function setupListeners() {
    // Start Call Button
    document.getElementById('call-setup-form').addEventListener('submit', submitCall);
    document.getElementById('mic-text-fallback').addEventListener('click', () => {
      if (!state.callActive) return;
      state.textOnly = true;
      state.micMuted = true;
      if (typeof stopListening === 'function') stopListening();
      window.pgTextOpen = true;
      document.getElementById('customer-text-form').hidden = false;
      document.getElementById('toggle-text').setAttribute('aria-expanded', 'true');
      document.getElementById('customer-text').focus();
      document.getElementById('mic-text-fallback').hidden = true;
      document.getElementById('enable-voice').hidden = false;
      state.lkRoom?.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({type:'input_mode', typed:true})), {reliable:true}).catch(() => {});
    });

    const enableVoice = document.getElementById('enable-voice');
    if (enableVoice && typeof enableVoice.addEventListener === 'function') enableVoice.addEventListener('click', async () => {
      if (!state.callActive) return;
      state.textOnly = false;
      state.micMuted = false;
      document.getElementById('enable-voice').hidden = true;
      els.btnMicToggle.classList.add('active');
      els.micLabel.textContent = 'Micro Bật';
      state.lkRoom?.localParticipant.publishData(new TextEncoder().encode(JSON.stringify({type:'input_mode', typed:false})), {reliable:true}).catch(() => {});
      await syncLiveKitMicrophone();
    });

    // End Call Button
    els.btnEndCall.addEventListener('click', endCall);

    // Mic Toggle Button
    els.btnMicToggle.addEventListener('click', async () => {
      state.micMuted = !state.micMuted;
      if (state.lkRoom) state.lkRoom.localParticipant.publishData(new TextEncoder().encode(
        JSON.stringify({type:'voice_input_state', muted:state.micMuted})), {reliable:true}).catch(() => {});
      testEvidence('microphone_toggle', {muted: state.micMuted});
      if (state.micMuted) {
        els.btnMicToggle.classList.remove('active');
        els.micLabel.textContent = 'Micro Tắt';
        if (state.lkRoom) {
          try {
            await syncLiveKitMicrophone();
          } catch (e) {}
        } else {
          stopListening();
        }
        setCallVisualState('', 'Micro đã tắt');
      } else {
        els.btnMicToggle.classList.add('active');
        els.micLabel.textContent = 'Micro Bật';
        if (state.lkRoom) {
          try {
            await syncLiveKitMicrophone();
          } catch (e) {}
          if (state.lkAgentState === 'listening' && !state.isTerminal) {
            setCallVisualState('listening', 'Đang nghe bạn nói...');
          }
        } else {
          if (!state.isBotSpeaking && !state.isProcessing) {
            startListening();
          }
        }
      }
    });

    // Speaker Toggle Button
    els.btnSpeakerToggle.addEventListener('click', () => {
      if (state.lkRoom) state.lkRoom.startAudio().catch(() => {});
      state.speakerMuted = !state.speakerMuted;
      testEvidence('speaker_toggle', {muted: state.speakerMuted});
      const remoteAudio = document.getElementById('lk-remote-audio');
      if (state.speakerMuted) {
        els.btnSpeakerToggle.classList.remove('active');
        els.speakerLabel.textContent = 'Loa Tắt';
        if (remoteAudio) remoteAudio.muted = true;
        stopBotSpeaking();
      } else {
        els.btnSpeakerToggle.classList.add('active');
        els.speakerLabel.textContent = 'Loa Ngoài';
        if (remoteAudio) remoteAudio.muted = false;
      }
      reportVoiceOutput();
    });
  }

  function reportVoiceOutput(forced, playback) {
    const room = state.lkRoom;
    if (!room) return;
    const audio = document.getElementById('lk-remote-audio');
    const available = forced !== false && !state.speakerMuted && Boolean(audio
      && !audio.paused && !audio.muted && !audio.error && audio.srcObject
      && audio.srcObject.getAudioTracks().some(track => track.readyState === 'live'));
    const data = playback ? {type: 'voice_delivery_ack', response_id: playback.response_id,
      segment_id: playback.segment_id, playback_id: playback.playback_id, available}
      : {type: 'voice_output_state', protocol: 1, available};
    // This reports application output readiness, not whether the caller heard it.
    room.localParticipant.publishData(new TextEncoder().encode(JSON.stringify(data)),
      {reliable: true}).catch(() => {});
  }

  // Khởi tạo và kiểm tra trạng thái máy chủ
  document.addEventListener('DOMContentLoaded', async () => {
    state.recognition = initSpeechRecognition();
    setupListeners();
    document.getElementById('booking-result-copy').addEventListener('click', async () => {
      if (!state.bookingResult) return;
      try {
        await navigator.clipboard.writeText(state.bookingResult.booking_reference);
        document.getElementById('booking-result-copy').textContent = 'Đã sao chép';
      } catch (_) {
        document.getElementById('booking-result-audio').textContent = 'Bạn có thể chọn và sao chép mã đơn ở trên.';
      }
    });
    window.addEventListener('parrotgo:booking-summary', event => {
      // Page reload recovery for the signed-in owner of the call (read-only summary).
      if (state.callActive || !saveBookingResult({...event.detail, booking_status: 'booked'})) return;
      els.screenSetup.style.display = 'none';
    });
    document.getElementById('booking-result-new').addEventListener('click', () => {
      if (state.callActive) return;
      state.bookingResult = null;
      document.getElementById('booking-result').hidden = true;
      document.getElementById('booking-result-copy').textContent = 'Sao chép mã đơn';
      els.screenSetup.style.display = 'flex';
    });

    try {
      const res = await fetch('/api/health');
      if (res.ok) {
        const health = await res.json();
        window.pgProduction = health.production;
        console.log('ParrotGo Health:', health);
      }
    } catch (e) {}
  });

})();
