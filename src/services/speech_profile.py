"""LOC-01: speech language profile (offline abstraction; nothing changes unless explicitly enabled).

The installed livekit-plugins-azure (1.8.6) accepts `language=[...]` for STT and then enables Azure Continuous
language identification (AutoDetectSourceLanguageConfig). VOICE_BILINGUAL_STT_ENABLED=false keeps the current
single vi-VN recognizer. TTS uses one voice per instance; an English voice is configured but not yet switched per
turn (that needs a live intelligibility and latency test before it is wired).
"""

from src.config import settings


def stt_languages():
    """Recognizer language(s) for the voice worker: 'vi-VN' (default) or ['vi-VN', 'en-US'] when approved."""
    return ["vi-VN", "en-US"] if settings.VOICE_BILINGUAL_STT_ENABLED else "vi-VN"


def tts_voice(language="vi"):
    """Voice for a reply language. English falls back to the Vietnamese voice until an English voice is approved."""
    if language == "en" and settings.VOICE_TTS_VOICE_EN:
        return settings.VOICE_TTS_VOICE_EN
    return settings.VOICE_TTS_VOICE_VI
