"""
ParrotGo - Script đo độ trễ phản hồi (Latency Benchmark)
Đo lường chi tiết thời gian phản hồi của từng thành phần:
1. LLM (Gemini / Groq)
2. Tra cứu bản đồ (Vietmap Geocoding / Routing)
3. Toàn bộ chu trình xử lý lượt thoại (LangGraph End-to-End)
4. Tổng hợp giọng nói (Azure Neural TTS)
"""

import os
import sys
import time
from pathlib import Path

# Add project root to sys.path
PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from src.config import settings
from src.cli.runner import SessionRunner
import httpx


def test_turn_latencies():
    print("=" * 70)
    print("🚀 PARROTGO LATENCY BENCHMARK TOOL")
    print(f"📌 LLM Provider: {settings.LLM_MODE.upper()} (Model: {settings.GEMINI_MODEL if settings.LLM_MODE == 'gemini' else settings.GROQ_MODEL})")
    print(f"📌 Map Mode:    {settings.MAP_MODE.upper()}")
    print("=" * 70)

    runner = SessionRunner(phone="0988888888", name="Anh Nam", city="Hà Nội", debug=False)

    test_turns = [
        "Tôi muốn đặt xe từ Hồ Gươm về Cầu Giấy",
        "Tôi muốn đi xe máy 1 người",
        "Có được mang theo thú cưng không em?",
        "Đúng rồi, đặt xe cho tôi nhé",
    ]

    total_time = 0.0

    print("\n[1] ĐO ĐỘ TRỄ XỬ LÝ LƯỢT THOẠI (NÃO BỘ LANGGRAPH + LLM):")
    print("-" * 70)

    for idx, utterance in enumerate(test_turns, 1):
        t0 = time.perf_counter()
        bot_response = runner.handle_turn(utterance)
        elapsed_ms = (time.perf_counter() - t0) * 1000
        total_time += elapsed_ms

        print(f"Lượt {idx}:")
        print(f"  👤 Khách: \"{utterance}\"")
        print(f"  🤖 Bot:   \"{bot_response}\"")
        print(f"  ⏱️ Độ trễ: {elapsed_ms:.1f} ms\n")

    avg_ms = total_time / len(test_turns)
    print(f"👉 Độ trễ trung bình của não bộ LLM: {avg_ms:.1f} ms")

    # Đo độ trễ Azure TTS
    azure_key = os.getenv("AZURE_SPEECH_KEY")
    azure_region = os.getenv("AZURE_SPEECH_REGION", "southeastasia")

    if azure_key:
        print("\n[2] ĐO ĐỘ TRỄ TỔNG HỢP GIỌNG NÓI (AZURE NEURAL TTS):")
        print("-" * 70)
        sample_text = "Dạ ParrotGo xin chào quý khách, em có thể giúp gì cho mình ạ?"
        t0 = time.perf_counter()
        try:
            url = f"https://{azure_region}.tts.speech.microsoft.com/cognitiveservices/v1"
            headers = {
                "Ocp-Apim-Subscription-Key": azure_key,
                "Content-Type": "application/ssml+xml",
                "X-Microsoft-OutputFormat": "audio-16khz-128kbitrate-mono-mp3",
            }
            ssml = f"<speak version='1.0' xml:lang='vi-VN'><voice name='vi-VN-HoaiMyNeural'>{sample_text}</voice></speak>"
            with httpx.Client(timeout=10.0) as client:
                resp = client.post(url, headers=headers, content=ssml.encode("utf-8"))
                tts_ms = (time.perf_counter() - t0) * 1000
                if resp.status_code == 200:
                    print(f"  🔊 Câu mẫu: \"{sample_text}\"")
                    print(f"  ⏱️ Độ trễ Azure TTS: {tts_ms:.1f} ms ({len(resp.content)} bytes audio)")
                    print(f"\n👉 TỔNG ĐỘ TRỄ TOÀN HỆ THỐNG (Turn + TTS): ~{avg_ms + tts_ms:.1f} ms")
                else:
                    print(f"  ⚠️ Lỗi gọi Azure TTS ({resp.status_code}): {resp.text}")
        except Exception as e:
            print(f"  ⚠️ Lỗi kết nối Azure TTS: {e}")

    print("=" * 70)


if __name__ == "__main__":
    test_turn_latencies()
