"""PR-09G (B7): a change command keeps its verb/subject in the same clause; genuine multi-intent turns still split and
negation stays attached. Offline, mock providers."""

import pytest

from src.cli.runner import SessionRunner
from src.services.utterance import clauses


@pytest.mark.parametrize("text", [
    "Đổi giờ đón sang ngay bây giờ.",
    "Sửa giờ đón thành 7 giờ.",
    "Đổi giờ đón sang 8 giờ sáng mai.",
    "Cho tôi đi ngay bây giờ.",
    "à Đổi giờ đón sang ngay bây giờ",
    "Tôi chọn xe 7 chỗ.",
])
def test_command_head_is_not_split_from_its_object(text):
    assert len(clauses(text)) == 1, clauses(text)


@pytest.mark.parametrize("text,expected", [
    # ", có 2 người" is not a clause boundary today (START has no bare "có N người"); out of B7 scope.
    ("Xe 4 chỗ, có 2 người, đi ngay bây giờ.", ["Xe 4 chỗ, có 2 người", "đi ngay bây giờ."]),
    ("Tôi chọn xe 7 chỗ, có 3 người, đi ngay.", ["Tôi chọn xe 7 chỗ, có 3 người", "đi ngay."]),
    ("Tôi chọn xe 7 chỗ ghi chú mang ô.", ["Tôi chọn xe 7 chỗ", "ghi chú mang ô."]),
    ("Đón tôi ở Hồ Gươm giờ đón 8 giờ.", ["Đón tôi ở Hồ Gươm", "giờ đón 8 giờ."]),
    ("Xe bốn chỗ chở mấy người, cho tôi xe 7 chỗ.", ["Xe bốn chỗ chở mấy người", "cho tôi xe 7 chỗ."]),  # PR-09B
])
def test_genuine_multi_intent_turns_still_split(text, expected):
    assert clauses(text) == expected


@pytest.mark.parametrize("text,negated", [
    ("Không cần đổi sang xe 7 chỗ.", "Không cần đổi sang xe 7 chỗ"),
    ("Xe bảy chỗ chở mấy người, không cần đổi sang xe 7 chỗ.", "không cần đổi sang xe 7 chỗ"),
    ("Đừng đổi sang xe 7 chỗ.", "Đừng đổi sang xe 7 chỗ"),
])
def test_negation_stays_with_the_change(text, negated):
    assert any(negated in part for part in clauses(text)), clauses(text)


@pytest.fixture
def runner(tmp_path):
    r = SessionRunner(phone="0900000907", name="Khách thử", db_path=str(tmp_path / "pr09g.db"))
    r.start_new_session()
    return r


@pytest.mark.parametrize("prelude", [[], ["Cho tôi xe 4 chỗ."], ["Chúng tôi có 2 người."], ["Đón tôi sau 30 phút."]],
                         ids=["fresh", "vehicle-known", "party-known", "scheduled"])
def test_change_pickup_time_to_now_is_applied(runner, prelude):
    for line in prelude:
        runner.handle_turn(line)
    before = runner.voice_snapshot().get("booking_slots") or {}
    runner.handle_turn("Đổi giờ đón sang ngay bây giờ.")
    state = runner.voice_snapshot()
    slots = state["booking_slots"]
    assert slots["pickup_time"]["value"] == "now" and "ngay bây giờ" in state["final_response_text"]
    for name in ("vehicle_type", "passengers", "pickup", "destination"):
        if before:
            assert slots[name] == before[name], name


def test_go_now_request_sets_the_pickup_time(runner):
    runner.handle_turn("Cho tôi đi ngay bây giờ.")
    assert runner.voice_snapshot()["booking_slots"]["pickup_time"]["value"] == "now"


def test_vehicle_and_passengers_commands_are_unaffected(runner):
    runner.handle_turn("Tôi chọn xe 7 chỗ, có 3 người.")
    slots = runner.voice_snapshot()["booking_slots"]
    assert slots["vehicle_type"]["value"] == "oto_7_cho" and slots["passengers"]["value"] == 3


@pytest.mark.parametrize("text", [
    "Đổi giờ đón sang ngay bây giờ.", "Sửa giờ đón thành 7 giờ.", "Đổi giờ đón sang 8 giờ sáng mai.",
    "Cho tôi đi ngay bây giờ.", "Tôi chọn xe 7 chỗ, có 3 người, đi ngay.", "Tôi chọn xe 7 chỗ ghi chú mang ô.",
])
def test_live_path_sends_the_whole_utterance_to_the_model(monkeypatch, text):
    # Live configuration with a stubbed provider: no deterministic pre-LLM branch may answer these turns, and the
    # model receives the customer's sentence unchanged.
    from src.config import settings
    from src.core.state import get_initial_booking_slots
    from src.services.nlu import extractor
    from src.services.nlu.rules import _result
    seen = []
    monkeypatch.setattr(settings, "LLM_MODE", "gemini")
    monkeypatch.setattr(extractor, "validate_provider_configuration", lambda: ("gemini", "x", "y"))
    monkeypatch.setattr(extractor, "extract_live", lambda context: seen.append(context["user_text"]) or _result(["unclear"], [], []))
    extractor.run_llm_extractor({"user_text": text, "booking_slots": get_initial_booking_slots(),
                                 "last_bot_action": {"action_type": "ask_slot", "target_slots": ["pickup"], "metadata": {}},
                                 "timezone": "Asia/Ho_Chi_Minh", "turn_received_at": "2026-10-17T09:00:00+07:00",
                                 "booking_revision": 0})
    assert seen == [text]
