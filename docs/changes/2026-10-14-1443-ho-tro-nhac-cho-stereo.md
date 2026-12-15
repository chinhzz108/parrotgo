# Stereo PCM16 hold music

Time: 2026-10-14 14:43 Asia/Ho_Chi_Minh (UTC+7).

## Yêu cầu và mục tiêu

User requested stereo hold-music support. Scope: validation, worker startup, LiveKit hold playback and current documentation. Existing uncommitted changes and audio asset were preserved.

## Hành vi trước và sau

Previously only mono PCM16 WAV was accepted and frames hardcoded one channel. Now nonempty mono and stereo PCM16 WAV are accepted. Playback preserves interleaved channel samples, configures AudioSource/AudioFrame with the file channel count, and computes samples per channel as byte length / (2 * channels).

## File/module đã thay đổi

src/cli/production.py; src/livekit_agent.py; src/services/dashboard_voice.py; tests/test_production_features.py; .env.example; docs/DEPLOYMENT_VPS.md; docs/DASHBOARD.md; assets/audio/README.md. No audio file modification.

## Quyết định kỹ thuật và lý do

Keep PCM16 and one/two-channel validation. Match source/frame channel metadata to WAV data rather than downmixing. CLI full-length validation multiplies expected bytes by channel count. Tests use real LiveKit AudioFrame with mocked source/network and distinct left/right samples; assert duration, sample preservation and cleanup on cancellation.

## Kiểm thử

Targeted command: .venv/Scripts/python.exe -m pytest tests/test_production_features.py tests/test_voice_controller.py -q -p no:cacheprovider --basetemp=.tmp/stereo/targeted --junitxml=reports/stereo-targeted.xml. Result: 47 passed. Explicit offline environment before imports: LLM_MODE=mock, MAP_MODE=mock, RAG_ENABLED=false, PERSISTENT_DB_PATH=.tmp/stereo/bookings.sqlite3, ADMISSION_DB_PATH=.tmp/stereo/admission.sqlite3. Existing assets/audio/hold.wav check-audio passed: stereo PCM16, 44100 Hz. Full suite command: .venv/Scripts/python.exe -m pytest -q -p no:cacheprovider --basetemp=.tmp/stereo/full --junitxml=reports/stereo-full.xml. Result: 341 passed, 0 failed, 2 dependency deprecation warnings in 102.00 seconds. git diff --check passed (existing CRLF warnings only).

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Mono remains supported; stereo requires no new environment variable. HTTP API, database schema, provider/model settings and entrypoints unchanged. Documentation now permits mono or stereo PCM16; README conversion example uses two channels.

## Hạn chế còn lại và cách hoàn tác

No live LiveKit/browser listening, GHCR build, SSH or VPS deployment performed. Offline tests verify PCM/frame metadata, not end-to-end negotiated stereo playback. No commit/push. Roll back only stereo changes in listed files while preserving pre-existing edits; no DB rollback required.

