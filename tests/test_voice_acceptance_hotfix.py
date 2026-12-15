"""P0/P1 regressions found during controlled voice acceptance."""

import asyncio
from types import SimpleNamespace

from src.config import settings
from src.services import vietmap_v4


def test_terminal_wait_allows_delayed_tts_after_booking_commit(monkeypatch):
    from tests.test_voice_controller import controller, eventually

    async def exercise():
        monkeypatch.setattr(settings, "VOICE_CLOSE_TIMEOUT_SECONDS", 0.02)
        monkeypatch.setattr(settings, "VOICE_AUDIO_TIMEOUT_SECONDS", 0.15)
        c, _runner, session, events = controller()
        c.delivery.required = True
        c.terminal = True
        state = {"booking_status": "booked", "booking_id": "booking-1",
                 "final_response_text": "Đã lưu yêu cầu. Mã đơn booking-1."}
        c.notify_terminal(state)
        result = next(e for e in events if e["type"] == "booking_result")

        async def delayed_final_audio():
            await asyncio.sleep(0.05)
            speech = asyncio.create_task(c.speak(state["final_response_text"], "response"))
            await eventually(lambda: bool(session.speeches))
            session.speeches[-1][2].finish()
            await speech

        c.processing = asyncio.create_task(delayed_final_audio())
        waiter = asyncio.create_task(c.wait_for_terminal_playout())
        await eventually(lambda: bool(session.speeches))
        await c.processing
        await eventually(lambda: c.playback is None)
        c.on_booking_result_ack(result)
        assert await asyncio.wait_for(waiter, 0.2) == "delivered"
        await c.aclose()

    asyncio.run(exercise())


def test_street_without_city_is_not_rejected_as_out_of_area(monkeypatch):
    monkeypatch.setattr(settings, "ADDRESS_VERIFICATION_ENABLED", True)
    monkeypatch.setattr(settings, "SERVICE_AREA_MODE", "pilot")
    monkeypatch.setattr(settings, "SERVICE_AREA_PROVINCES", "Hà Nội")
    from src.services.maps.client import vietmap_client

    def fake_get(_client, endpoint, params):
        if "autocomplete" in endpoint:
            return [{"ref_id": "hn-54", "name": "54 Nguyễn Chí Thanh",
                     "display": "54 Nguyễn Chí Thanh, Hà Nội",
                     "city": "Hà Nội", "ward": "Phường Láng",
                     "street": "Nguyễn Chí Thanh", "hs_num": "54"}]
        return {"lat": 21.0187, "lng": 105.8127,
                "display": "54 Nguyễn Chí Thanh, Hà Nội",
                "city": "Hà Nội"}

    monkeypatch.setattr(vietmap_v4, "_get_json", fake_get)
    out = vietmap_v4.resolve(SimpleNamespace(api_key="placeholder"), "54 Nguyễn Chí Thanh", {})
    assert out["tool_status"] != "NOT_FOUND" or out.get("clarification_kind") != "out_of_area"
