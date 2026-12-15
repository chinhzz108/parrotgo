"""LOC-01 hardening: language detection boundaries, entrance parsing safety, elderly phrasing and evidence.
Offline only; text level (no STT/TTS)."""

import pytest

from src.config import settings
from tests.test_loc01_location_bilingual import VI_MARKS, _english, _runner, _say, _slots, mock_runtime  # noqa: F401


@pytest.mark.parametrize("text,current,expected", [
    ("I want to go to Tran Quoc Hoan Street", "vi", ("en", False)),
    ("Can we speak Vietnamese?", "en", ("vi", True)),
    ("Cho tôi nói tiếng Anh được không?", "vi", ("en", True)),
    ("Yes", "en", ("en", False)),                                   # short replies keep the language
    ("Yes", "vi", ("vi", False)),
    ("ok", "vi", ("vi", False)),
    ("don toi o ho guom", "vi", ("vi", False)),                     # unaccented Vietnamese is not English
    ("Đón bác ở Times City, main entrance", "vi", ("vi", False)),   # code-switching with Vietnamese marks
    ("Times City", "vi", ("vi", False)),                            # a bare place name is not a language change
    ("Vincom Mega Mall Ocean Park", "en", ("en", False)),
])
def test_language_detection_boundaries(text, current, expected):
    from src.services.language import detect_language
    assert detect_language(text, current) == expected


@pytest.mark.parametrize("raw,expected", [
    ("Times City, tòa T5", ("Times City", "Tòa T5")),
    ("Vinhomes Ocean Park, sảnh A", ("Vinhomes Ocean Park", "Sảnh A")),
    ("Sân bay Nội Bài, nhà ga T2", ("Sân bay Nội Bài", "Nhà ga T2")),
    ("Royal City tòa R1 tầng 5", ("Royal City", "Tòa R1, tầng 5")),
    ("Times City, main entrance", ("Times City", "Lối vào chính")),
    ("tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội", None),       # a named building is the place
    ("cổng cấp cứu Bệnh viện E", None),                              # Vietnamese gates keep existing handling
    ("tòa T5", None),                                                # nothing left to search for
    ("15 Lê Văn Lương, Hà Nội", None),
])
def test_entrance_split_is_strict(raw, expected):
    from src.services.driver_address import split_entrance
    assert split_entrance(raw) == (expected or (raw, None))


def test_entrance_never_upgrades_location_evidence():
    from src.services.location_evidence import location_evidence
    street = {"address_name": "Đường Lê Văn Lương", "components": {"street": "Lê Văn Lương", "province_city": "Hà Nội"},
              "location_precision": "road", "coords": {"lat": 21.0, "lng": 105.8}}
    with_tower = {**street, "entrance_detail": "Tòa T5", "entrance_verified": False}
    assert location_evidence(street)["level"] == location_evidence(with_tower)["level"] == "STREET_LEVEL"
    assert location_evidence(with_tower)["exact_pin"] is False


def test_poi_with_unverified_entrance_is_not_an_exact_pin():
    from src.services.location_evidence import location_evidence
    poi = {"address_name": "Vinhomes Times City", "components": {"province_city": "Hà Nội"}, "location_precision": "poi",
           "coords": {"lat": 20.995, "lng": 105.867}, "entrance_detail": "Tòa T5", "entrance_verified": False}
    evidence = location_evidence(poi)
    assert evidence["level"] == "POI_LEVEL" and evidence["verified_coordinates"] is True and evidence["exact_pin"] is False


@pytest.mark.parametrize("utterance", ["Bác không nhớ số nhà đâu", "Tôi không biết địa chỉ cụ thể", "Quên mất số nhà rồi"])
def test_forgotten_house_number_variants_ask_for_a_nearby_place(mock_runtime, tmp_path, utterance):
    r = _runner(tmp_path)
    _say(r, "Đón tôi ở đường Lê Văn Lương, Hà Nội")
    reply, state = _say(r, utterance)
    assert state["last_bot_action"]["metadata"].get("type") == "nearby_landmark", reply


def test_forgotten_house_number_in_english(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    _say(r, "Please pick me up at Le Van Luong Street, Hanoi")
    reply, state = _say(r, "I don't know the exact address")
    assert state["last_bot_action"]["metadata"].get("type") == "nearby_landmark" and _english(reply), reply


@pytest.mark.parametrize("pronoun", ["bác", "cháu", "ông", "bà", "cô", "chú"])
def test_kinship_pronouns_do_not_enter_the_address(mock_runtime, tmp_path, pronoun):
    r = _runner(tmp_path)
    reply, state = _say(r, f"Đón {pronoun} ở 15 Lê Văn Lương, Hà Nội")
    assert "15 Lê Văn Lương" in reply and not (_slots(state)["pickup"].get("raw") or "").lower().startswith(pronoun)


@pytest.mark.parametrize("text", ["Speak more slowly please", "Can you slow down?", "Cháu nói chậm lại nhé", "Nói chậm hơn một chút"])
def test_slow_speech_requests_are_controls(text):
    from src.services.utterance import conversation_control
    control = conversation_control(text)
    assert control and control["command"] == "slow" and not control["remaining"]


def test_proper_nouns_are_never_translated_in_english_replies(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Please pick me up at 15 Le Van Luong, Hanoi")
    assert "Lê Văn Lương" in reply and _english(reply)


def test_english_guest_asked_for_contact_in_english_before_booking(mock_runtime, tmp_path):
    from src.cli.runner import SessionRunner
    from src.db.dashboard_migrations import migrate_dashboard
    from src.db.sqlite_manager import SQLiteManager
    path = tmp_path / "guest.sqlite3"
    SQLiteManager(str(path)); migrate_dashboard(str(path))
    r = SessionRunner(phone="", name="Guest", db_path=str(path), guest_key="guest:loc01")
    r.start_new_session()
    for text in ["I need a 4 seat car from 15 Le Van Luong, Hanoi to Hanoi Railway Station now", "Yes", "Yes"]:
        reply, state = _say(r, text)
    assert state["last_bot_action"]["metadata"].get("type") == "ask_contact" and _english(reply), reply
    assert state["booking_status"] != "booked"


def test_vietnamese_flow_is_unchanged_for_vietnamese_customers(mock_runtime, tmp_path):
    r = _runner(tmp_path)
    reply, state = _say(r, "Cho tôi xe 4 chỗ, đón tại 15 Lê Văn Lương, Hà Nội, đi Ga Hà Nội, đi ngay.")
    assert state.get("response_language") == "vi" and VI_MARKS.search(reply) and "Is that" not in reply


def test_speech_profile_defaults_keep_the_current_vietnamese_recognizer(monkeypatch):
    from src.services import speech_profile
    assert settings.VOICE_BILINGUAL_STT_ENABLED is False
    assert speech_profile.stt_languages() == "vi-VN"
    assert speech_profile.tts_voice("en") == speech_profile.tts_voice("vi") == "vi-VN-HoaiMyNeural"
    monkeypatch.setattr(settings, "VOICE_BILINGUAL_STT_ENABLED", True)
    monkeypatch.setattr(settings, "VOICE_TTS_VOICE_EN", "en-US-ExampleNeural")
    assert speech_profile.stt_languages() == ["vi-VN", "en-US"]
    assert speech_profile.tts_voice("en") == "en-US-ExampleNeural" and speech_profile.tts_voice("vi") == "vi-VN-HoaiMyNeural"


def test_installed_azure_plugin_accepts_a_language_list_for_identification():
    """Feasibility evidence for the flag above (no network): the plugin enables Continuous language ID."""
    import inspect
    from livekit.plugins.azure import stt
    source = inspect.getsource(stt)
    assert "AutoDetectSourceLanguageConfig" in source and "Continuous" in source
