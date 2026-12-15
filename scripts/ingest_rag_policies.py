"""Generate curated FAQ chunks and source the smoking rule directly from rag.md."""

import argparse
import json
import re
import sys
from pathlib import Path
from typing import Any, Dict, List

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.db.chroma_client import chroma_faq_client


def read_source_rule(rule_id: str) -> str:
    source = Path(__file__).resolve().parents[1] / "rag.md"
    if not source.exists():
        seed = source.parent / "data" / "seed_data" / "policy_faqs.json"
        chunks = json.loads(seed.read_text(encoding="utf-8"))
        for chunk in chunks:
            metadata = chunk.get("metadata") or {}
            if metadata.get("approved") is True and metadata.get("source") == f"rag.md#{rule_id}":
                return re.sub(r"^Dạ\s+|\s+ạ\.$", "", metadata["canonical_answer"]).strip()
        raise ValueError(f"Missing approved fallback for {rule_id}")
    text = source.read_text(encoding="utf-8-sig")
    match = re.search(rf"^-\s+\[{re.escape(rule_id)}\]\s+(.+)$", text, re.MULTILINE)
    if not match:
        raise ValueError(f"Missing source rule {rule_id} in {source}")
    return match.group(1).strip()


def build_all_rag_chunks() -> List[Dict[str, Any]]:
    """Generate curated policy chunks; these are summaries, not every source rule.
    
    The 9 base seed chunks from mvp-v1 are strictly preserved to maintain full
    backward-compatibility with existing unit and regression tests, while faq_pet_policy
    is promoted to approved: True per solution.md.
    """
    chunks = [
        {
            "id": "faq_smoking_policy",
            "document": "Quy định hút thuốc trong xe",
            "questions": [
                "Có được hút thuốc không?",
                "Hút thuốc trên xe được không?",
                "Tôi có được hút thuốc trong xe không?",
                "Có được hút thuốc lá trên xe không?",
                "Xe có cho hút thuốc không?",
                "Được hút thuốc không?",
                "Hút thuốc được không?",
            ],
            "keywords": ["hút thuốc", "thuốc lá"],
            "metadata": {
                "category": "policy",
                "sub_intent": "smoking",
                "vehicle_type": "all",
                "canonical_answer": "Dạ " + read_source_rule("RULE-04").rstrip(".").lower() + " ạ.",
                "source": "rag.md#RULE-04",
                "version": "v2",
                "approved": True,
            },
        },
        # === BASE SEED CHUNKS (Strictly preserved for test compatibility) ===
        {
            "id": "faq_pet_policy",
            "document": "Quy định mang theo thú cưng, chó, mèo khi đặt xe trên ParrotGo",
            "questions": [
                "Cho mang thú cưng lên xe không?",
                "Mang chó lên xe được không?",
                "Có chở mèo không?",
                "Có cho mang vật nuôi lên taxi không?",
                "Mang thú cưng lên xe có được không?",
            ],
            "keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "mang chó",
                "chở chó",
                "chó lên xe",
                "lồng",
            ],
            "excluded_keywords": [
                "ghế trẻ em",
                "giá cước",
                "phí chờ",
            ],
            "metadata": {
                "category": "policy",
                "sub_intent": "pet",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể mang theo thú cưng nhưng cần thông báo trước cho tổng đài hoặc tài xế, và thú cưng cần được giữ an toàn trong lồng hoặc túi vận chuyển phù hợp ạ.",
                "source": "rag.md#RULE-01..02",
                "version": "v2",
                "approved": True,
            },
        },
        {
            "id": "faq_child_seat",
            "document": "Quy định về ghế trẻ em và an toàn cho trẻ nhỏ trên ô tô",
            "metadata": {
                "category": "policy",
                "sub_intent": "child_seat",
                "vehicle_type": "all",
                "canonical_answer": "Dạ hiện tại em chưa có thông tin đã được xác nhận về ghế trẻ em ạ.",
                "source": "unverified_sample",
                "version": "v2",
                "approved": False,
            },
        },
        {
            "id": "faq_supported_vehicles",
            "document": "ParrotGo hỗ trợ những loại xe nào?",
            "questions": [
                "Có những loại xe nào?",
                "Có xe máy không?",
                "Có xe bốn chỗ không?",
                "Có xe bảy chỗ không?",
                "Tôi có thể đặt xe mấy chỗ?",
                "Dịch vụ có các loại xe gì?",
                "Có mấy loại xe?",
                "Có những loại xe gì?",
                "Có các loại xe nào?",
                "Ý tôi là có những loại xe nào?",
            ],
            "keywords": [
                "loại xe",
                "xe gì",
                "xe nào",
                "xe máy",
                "bốn chỗ",
                "bảy chỗ",
                "4 chỗ",
                "7 chỗ",
                "mấy chỗ",
                "mấy loại xe",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "vehicle_types",
                "vehicle_type": "all",
                "canonical_answer": "Dạ khi đặt qua tổng đài, bên em hỗ trợ hai loại xe là ô tô bốn chỗ và ô tô bảy chỗ ạ. Hiện tổng đài chưa hỗ trợ xe máy, nếu mình cần đặt xe máy em mời mình đặt qua ứng dụng Xanh SM ạ.",
                "source": "rag.md#CAR-01..03",
                "version": "v2",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_booking_information",
            "document": "Tôi cần cung cấp thông tin gì để đặt xe?",
            "questions": [
                "Đặt xe cần những thông tin gì?",
                "Cần nói gì để đặt xe?",
                "Tôi cần cung cấp gì?",
                "Thông tin nào là bắt buộc khi đặt xe?",
            ],
            "keywords": [
                "thông tin",
                "cung cấp",
                "cần nói gì",
                "cần gì",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "required_information",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình cho em điểm đón cụ thể, điểm đến và loại xe muốn đi. Nếu cần đón theo giờ hẹn, mình nói thêm ngày và giờ đón giúp em ạ.",
                "source": "architecture.md#2",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_booking_saved_only",
            "document": "Đặt xe thành công nghĩa là gì trong bản demo?",
            "questions": [
                "Hệ thống đã điều tài xế chưa?",
                "Đã có tài xế nhận chuyến chưa?",
                "Demo có gọi tài xế thật không?",
                "Bản demo có điều xe thật không?",
                "Lưu yêu cầu thành công nghĩa là gì?",
                "Đặt xe xong thì tài xế đã được gọi chưa?",
            ],
            "keywords": [
                "thành công",
                "tài xế",
                "điều xe",
                "demo",
                "lưu yêu cầu",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "demo_scope",
                "vehicle_type": "all",
                "canonical_answer": "Dạ bản demo chỉ lưu yêu cầu đặt xe sau khi mình xác nhận. Hiện chưa kết nối hệ thống điều xe hoặc tài xế ạ.",
                "source": "architecture.md#1",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_scheduled_pickup",
            "document": "Có thể hẹn giờ đón không?",
            "questions": [
                "Có thể đặt xe theo giờ hẹn không?",
                "Tôi muốn hẹn giờ đón thì cần nói gì?",
                "Đặt xe cho ngày mai được không?",
                "Có hỗ trợ đón theo lịch hẹn không?",
                "Có thể hẹn xe đón vào ngày mai không?",
                "Tôi muốn đặt chuyến đón vào ngày mai thì có được không?",
                "Mình có thể hẹn xe đến đón vào một ngày khác không?",
                "Muốn hẹn xe đón vào ngày mai thì cần nói gì?",
                "Tôi muốn xe đón lúc bảy giờ tối hôm nay có được không?",
            ],
            "keywords": [
                "giờ đón",
                "giờ hẹn",
                "hẹn giờ",
                "lịch hẹn",
                "ngày mai",
                "lịch đón",
                "hẹn đón",
                "hẹn xe",
                "ngày khác",
                "lúc mấy giờ",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "scheduled_pickup",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể yêu cầu đón theo giờ hẹn. Mình cho em ngày và giờ cụ thể trong tương lai để em ghi nhận chính xác ạ.",
                "source": "architecture.md#2; src/core/time_utils.py",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_stopovers",
            "document": "Tôi có thể thêm điểm dừng không?",
            "questions": [
                "Chuyến đi có thể ghé qua một chỗ không?",
                "Có hỗ trợ nhiều điểm dừng không?",
                "Tôi muốn ghé thêm một địa chỉ trên đường thì có được không?",
                "Tôi có thể bỏ điểm dừng đã nói không?",
                "Trên đường có thể ghé thêm một nơi không?",
                "Tôi muốn ghé một địa điểm trước khi tới nơi thì nói thế nào?",
                "Tôi muốn ghé thêm một chỗ trên đường được không?",
                "Tôi có thể yêu cầu xe dừng thêm một chỗ trên đường không?",
                "Tôi có thể đi qua nhiều địa chỉ trong một chuyến không?",
            ],
            "keywords": [
                "điểm dừng",
                "ghé qua",
                "ghé thêm",
                "dừng ở",
                "bỏ điểm dừng",
                "ghé",
                "đi qua",
                "dừng thêm",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "stopovers",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể thêm hoặc bỏ điểm dừng trước khi xác nhận yêu cầu. Mình nói rõ địa chỉ và thứ tự các điểm muốn ghé, em sẽ đọc lại trong tóm tắt ạ.",
                "source": "architecture.md#2; planner.md#5",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_modify_before_confirmation",
            "document": "Tôi có thể sửa thông tin trước khi xác nhận không?",
            "questions": [
                "Tôi có thể thay đổi thông tin chuyến đi không?",
                "Có thể đổi loại xe trước khi xác nhận không?",
                "Có thể sửa địa chỉ đón trước khi đặt xong không?",
                "Nếu tóm tắt sai thì tôi cần làm gì?",
                "Tôi muốn thay điểm đến thì cần làm gì?",
                "Tôi muốn đổi nơi đón thì phải nói thế nào?",
                "Tôi cần làm gì để thay loại xe đã chọn?",
                "Tôi muốn đổi giờ đón đã nói thì làm sao?",
                "Thay đổi thông tin đã ghi nhận trước khi xác nhận được không?",
            ],
            "keywords": [
                "sửa",
                "thay đổi",
                "đổi",
                "tóm tắt sai",
                "thay",
                "điều chỉnh",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "modify_booking",
                "vehicle_type": "all",
                "canonical_answer": "Dạ trước khi xác nhận, mình nói rõ thông tin cần sửa và giá trị mới. Em sẽ cập nhật rồi đọc lại tóm tắt để mình kiểm tra ạ.",
                "source": "planner.md#3",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },
        {
            "id": "faq_cancel_before_confirmation",
            "document": "Tôi có thể hủy yêu cầu trước khi xác nhận không?",
            "questions": [
                "Nếu không muốn đặt nữa thì làm thế nào?",
                "Có thể hủy yêu cầu đặt xe trong phiên này không?",
                "Hủy yêu cầu trong demo như thế nào?",
                "Tôi phải xác nhận hủy không?",
            ],
            "keywords": [
                "hủy",
                "không muốn đặt nữa",
                "không đặt nữa",
            ],
            "metadata": {
                "category": "booking_help",
                "sub_intent": "cancel_booking",
                "vehicle_type": "all",
                "canonical_answer": "Dạ nếu muốn hủy yêu cầu trong phiên này, mình nói yêu cầu hủy. Em sẽ hỏi lại để mình xác nhận trước khi kết thúc phiên ạ.",
                "source": "planner.md#3",
                "version": "mvp-v1",
                "approved": True,
            },
            "excluded_keywords": [
                "thú cưng",
                "chó",
                "mèo",
                "vật nuôi",
                "ghế trẻ em",
                "trẻ nhỏ",
                "trẻ em",
                "em bé",
                "giá",
                "phí",
                "cước",
                "mang chó",
                "chở chó",
                "chó lên xe",
            ],
        },

        # === EXPANDED POLICIES FROM RAG.MD (Calibrated keywords & exclusion sets) ===
        # 1. GEN - Quy định chung
        {
            "id": "faq_general_service",
            "document": "Quy định chung về dịch vụ đặt xe qua tổng đài Xanh SM",
            "questions": [
                "Tổng đài hoạt động những khung giờ nào?",
                "Đặt xe qua tổng đài có cần tải app không?",
                "Có cần tạo tài khoản để gọi xe không?",
                "Đặt xe qua tổng đài có mất phí tạo cuốc không?",
                "Tổng đài có làm việc ban đêm không?",
            ],
            "keywords": ["tổng đài", "24/7", "tài khoản", "ứng dụng", "phí đặt xe", "ngày lễ"],
            "excluded_keywords": ["giá cước", "thú cưng", "hủy chuyến", "thay", "đổi", "sửa", "thời gian chờ"],
            "metadata": {
                "category": "policy",
                "sub_intent": "general_service",
                "vehicle_type": "all",
                "canonical_answer": "Dạ tổng đài Xanh SM hỗ trợ khách hàng 24/7 kể cả ngày lễ và cuối tuần ạ. Mình không cần tải app hay tạo tài khoản, và tổng đài không thu phí riêng cho việc tạo yêu cầu đặt xe ạ.",
                "source": "rag.md#GEN-01..07",
                "version": "v2",
                "approved": True,
            },
        },
        # 4. PICK - Điểm đón & Quy tắc [PICK-09]
        {
            "id": "faq_pickup_location_rules",
            "document": "Quy định về điểm đón và đón tại ngõ nhỏ hoặc vị trí khó tìm",
            "questions": [
                "Xe có vào đón tận nơi trong ngõ ngách được không?",
                "Điểm đón ở đường cấm dừng đỗ thì làm sao?",
                "Nếu ngõ nhỏ xe ô tô không vào được thì đón ở đâu?",
                "Đón ở cổng bệnh viện hoặc tòa nhà được không?",
            ],
            "keywords": ["ngõ nhỏ", "hẻm", "ngách", "cổng bệnh viện", "cấm dừng đỗ", "đầu ngõ"],
            "excluded_keywords": ["hủy chuyến", "thời gian chờ", "thay", "đổi", "sửa", "điều chỉnh"],
            "metadata": {
                "category": "policy",
                "sub_intent": "pickup_location",
                "vehicle_type": "all",
                "canonical_answer": "Dạ tài xế có thể đón tại cổng tòa nhà, bệnh viện hoặc vị trí thuận tiện ạ. Với các ngõ nhỏ hoặc đường cấm dừng đỗ mà ô tô không vào được, mình vui lòng di chuyển ra đầu ngõ hoặc vị trí an toàn gần đó giúp em ạ.",
                "source": "rag.md#PICK-01..09",
                "version": "v2",
                "approved": True,
            },
        },
        # 5. DEST - Điểm đến & Vùng tối thiểu
        {
            "id": "faq_destination_rules",
            "document": "Quy định về điểm đến ở mức vùng tối thiểu khi chưa biết số nhà",
            "questions": [
                "Chưa biết chính xác số nhà điểm đến có đặt xe được không?",
                "Chỉ biết xã phường điểm đến có đi được không?",
                "Tôi chỉ biết đi về quận Cầu Giấy thôi được không?",
            ],
            "keywords": ["vùng tối thiểu", "chưa biết số nhà", "xã phường điểm đến", "quận huyện điểm đến"],
            "excluded_keywords": ["sửa", "thay", "thay đổi", "đổi", "trước khi xác nhận", "thú cưng", "thời gian chờ", "điều chỉnh"],
            "metadata": {
                "category": "policy",
                "sub_intent": "destination_policy",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình chỉ cần cung cấp khu vực xã/phường hoặc quận/huyện dự kiến là đã có thể đặt xe, sau đó trao đổi số nhà chi tiết với tài xế khi lên xe ạ.",
                "source": "rag.md#DEST-01..06",
                "version": "v2",
                "approved": True,
            },
        },
        # 6. MULTI - Đặt hộ và đặt nhiều xe
        {
            "id": "faq_booking_for_others",
            "document": "Quy định về đặt xe hộ người khác và đặt nhiều xe cùng lúc",
            "questions": [
                "Tôi có thể đặt xe hộ người thân được không?",
                "Đặt xe cho người khác cần cung cấp thông tin gì?",
                "Có thể đặt 2 xe hoặc nhiều xe cùng lúc không?",
                "Người già không có smartphone có đi xe được không?",
            ],
            "keywords": ["đặt hộ", "đặt cho người khác", "nhiều xe", "người thân", "2 xe"],
            "excluded_keywords": ["thú cưng", "hủy chuyến", "thay", "đổi", "sửa"],
            "metadata": {
                "category": "policy",
                "sub_intent": "booking_for_others",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình hoàn toàn có thể đặt xe hộ người khác hoặc đặt nhiều xe cùng lúc ạ. Khi đặt hộ, mình chỉ cần cung cấp địa chỉ đón và số điện thoại của người trực tiếp đi xe để tài xế liên hệ ạ.",
                "source": "rag.md#MULTI-01..07",
                "version": "v2",
                "approved": True,
            },
        },
        # 8. DISP & 9. ETA - Điều phối và Thời gian xe đến
        {
            "id": "faq_dispatch_and_eta",
            "document": "Bao lâu thì xe đến và quy trình điều phối xe như thế nào?",
            "questions": [
                "Bao lâu thì tài xế đến đón?",
                "Sau khi đặt thì mất mấy phút xe tới?",
                "Tài xế đến muộn thì làm sao?",
                "Tôi có được chọn tài xế cụ thể không?",
            ],
            "keywords": ["bao lâu xe đến", "mấy phút tới", "thời gian đến", "tài xế đến", "chọn tài xế"],
            "excluded_keywords": ["phí chờ", "thời gian chờ đón", "thay", "đổi", "sửa"],
            "metadata": {
                "category": "policy",
                "sub_intent": "dispatch_eta",
                "vehicle_type": "all",
                "canonical_answer": "Dạ thời gian xe đến phụ thuộc vào vị trí tài xế và mật độ giao thông thực tế ạ. Khi có tài xế nhận chuyến, hệ thống sẽ gửi thông báo biển số xe và thời gian dự kiến đón đến số điện thoại của mình ạ.",
                "source": "rag.md#DISP-01..05; rag.md#ETA-01..04",
                "version": "v2",
                "approved": True,
            },
        },
        # 10. WAIT - Phí chờ
        {
            "id": "faq_waiting_fee",
            "document": "Quy định về thời gian chờ và phụ phí chờ đón khách",
            "questions": [
                "Thời gian chờ tính phí thế nào?",
                "Tài xế đợi bao lâu thì tính tiền?",
                "Phí chờ một phút là bao nhiêu tiền?",
                "Được đợi miễn phí mấy phút?",
                "Phí chờ tính thế nào?",
            ],
            "keywords": ["thời gian chờ", "phí chờ", "3000", "5 phút", "tính phí chờ", "chờ bao lâu"],
            "excluded_keywords": ["hủy chuyến", "đặt trước", "thay", "đổi", "sửa", "chỗ đón", "nơi đón", "điểm đến"],
            "metadata": {
                "category": "policy",
                "sub_intent": "waiting_fee",
                "vehicle_type": "all",
                "canonical_answer": "Dạ tài xế sẽ đợi miễn phí tối đa 5 phút kể từ khi đến điểm đón ạ. Sau 5 phút, phụ phí chờ sẽ được tính là 3.000 đồng cho mỗi phút chờ tiếp theo ạ.",
                "source": "rag.md#WAIT-02..03; rag.md#FEE-05",
                "version": "v2",
                "approved": True,
            },
        },
        # 13. FARE - Giá cước
        {
            "id": "faq_fares_and_pricing",
            "document": "Cách tính giá cước xe 4 chỗ và 7 chỗ qua tổng đài",
            "questions": [
                "Giá cước xe 4 chỗ tính thế nào?",
                "Giá cước xe 7 chỗ là bao nhiêu?",
                "Một km bao nhiêu tiền?",
                "Giá mở cửa xe là bao nhiêu?",
                "Đi taxi Xanh SM tính tiền theo km thế nào?",
                "Tính tiền thế nào đấy?",
                "Tính tiền thế nào?",
                "Giá cả thế nào?",
                "Giá cả như thế nào?",
                "Hết bao nhiêu tiền?",
                "Cách tính tiền như thế nào?",
                "Bảng giá cước thế nào?",
                "Cước phí tính ra sao?",
                "Giá cước",
                "Giá cước bao nhiêu mỗi km?",
                "Giá cước thế nào?",
                "Giá cước là bao nhiêu?",
                "Giá cước loại xe này thế nào?",
                "Xe 4 chỗ bao nhiêu tiền một km?",
                "Xe 7 chỗ bao nhiêu tiền một km?",
                "Xe 4 chỗ giá bao nhiêu?",
                "Xe 7 chỗ giá bao nhiêu?",
                "Xe 4 chỗ giá bao nhiêu mỗi km?",
                "Xe 7 chỗ giá bao nhiêu mỗi km?",
                "Xe 4 chỗ chở mấy người và giá bao nhiêu?",
                "Xe 7 chỗ chở mấy người và giá bao nhiêu?",
            ],
            "keywords": [
                "giá cước",
                "giá",
                "cước",
                "tính tiền",
                "giá cả",
                "bao nhiêu tiền một km",
                "bao nhiêu tiền",
                "giá tiền",
                "bảng giá",
                "giá mở cửa",
                "cách tính tiền",
                "tiền cước",
                "18000",
                "14000",
                "24000",
                "17000",
            ],
            "excluded_keywords": ["thú cưng", "phí chờ", "hủy chuyến", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "fares",
                "vehicle_type": "all",
                "canonical_answer": "Dạ xe 4 chỗ có giá mở cửa 18.000 đồng cho 1 km đầu tiên, các km tiếp theo là 14.000 đồng/km ạ. Xe 7 chỗ có giá mở cửa 24.000 đồng cho 1 km đầu, và 17.000 đồng cho mỗi km tiếp theo ạ.",
                "source": "rag.md#FARE-05..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 14. FEE - Phụ phí cầu đường & Sân bay
        {
            "id": "faq_additional_fees",
            "document": "Quy định về phụ phí cầu đường, cao tốc và phí sân bay",
            "questions": [
                "Phí cầu đường ai trả?",
                "Có phải trả tiền vé qua trạm BOT không?",
                "Đi đường cao tốc có mất thêm tiền không?",
                "Phí vào sân bay tính thế nào?",
            ],
            "keywords": ["cầu đường", "cao tốc", "trạm thu phí", "BOT", "phí sân bay", "phụ phí"],
            "excluded_keywords": ["phí chờ", "hủy chuyến", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "toll_fees",
                "vehicle_type": "all",
                "canonical_answer": "Dạ cước chuyến đi chưa bao gồm phí cầu đường, cao tốc hoặc vé vào cổng sân bay ạ. Nếu hành trình phát sinh các chi phí này, khách hàng vui lòng thanh toán theo hóa đơn thực tế ạ.",
                "source": "rag.md#FEE-01..03",
                "version": "v2",
                "approved": True,
            },
        },
        # 15. PAY - Thanh toán
        {
            "id": "faq_payment_methods",
            "document": "Các phương thức thanh toán chuyến đi khi đặt qua tổng đài",
            "questions": [
                "Có thể thanh toán bằng những cách nào?",
                "Có trả bằng tiền mặt được không?",
                "Có chuyển khoản quét mã QR được không?",
                "Có phải chuyển tiền cọc trước không?",
            ],
            "keywords": ["thanh toán", "tiền mặt", "quét mã", "QR", "chuyển khoản", "trả tiền", "cọc"],
            "excluded_keywords": ["thú cưng", "phí chờ", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "payment",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể thanh toán bằng tiền mặt trực tiếp cho tài xế hoặc quét mã QR chuyển khoản sau khi kết thúc chuyến đi ạ. Mình không cần phải đặt cọc hay thanh toán trước ạ.",
                "source": "rag.md#PAY-01..04",
                "version": "v2",
                "approved": True,
            },
        },
        # 16. PROMO - Khuyến mại
        {
            "id": "faq_promotions",
            "document": "Quy định về khuyến mại và mã giảm giá khi đặt qua tổng đài",
            "questions": [
                "Đặt qua tổng đài có áp dụng mã giảm giá không?",
                "Có được dùng khuyến mại của app khi gọi tổng đài không?",
                "Làm sao để dùng mã ưu đãi?",
            ],
            "keywords": ["khuyến mại", "giảm giá", "mã giảm giá", "voucher", "ưu đãi"],
            "excluded_keywords": ["phí chờ", "thú cưng", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "promotions",
                "vehicle_type": "all",
                "canonical_answer": "Dạ các chương trình khuyến mại trên ứng dụng Xanh SM không tự động áp dụng khi gọi tổng đài ạ. Mình chỉ được áp dụng mã giảm giá nếu mã đó có điều kiện áp dụng cho kênh tổng đài ạ.",
                "source": "rag.md#PROMO-01..06",
                "version": "v2",
                "approved": True,
            },
        },
        # 17. LUG - Hành lý
        {
            "id": "faq_luggage_policy",
            "document": "Quy định về mang theo hành lý khi đi xe taxi Xanh SM",
            "questions": [
                "Có được mang nhiều vali cồng kềnh không?",
                "Hành lý nhiều thì nên đi xe nào?",
                "Có được chở hàng cấm hay chất cháy nổ không?",
            ],
            "keywords": ["hành lý", "vali", "cồng kềnh", "đồ đạc", "hàng hóa"],
            "excluded_keywords": ["thú cưng", "chó", "mèo", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "luggage",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình được mang theo hành lý cá nhân gọn gàng ạ. Nếu có nhiều vali hoặc đồ đạc cồng kềnh, em khuyên mình nên chọn xe 7 chỗ để có khoang chứa rộng rãi ạ. Xe không vận chuyển chất cháy nổ hay hàng cấm ạ.",
                "source": "rag.md#LUG-01..05",
                "version": "v2",
                "approved": True,
            },
        },
        # 18. SUP - Trẻ em & Người cao tuổi
        {
            "id": "faq_child_and_elderly_support",
            "document": "Chính sách đối với trẻ em, người cao tuổi và hành khách cần hỗ trợ",
            "questions": [
                "Trẻ em đi một mình có được không?",
                "Xe có sẵn ghế trẻ em không?",
                "Có hỗ trợ người già đi xe lăn gấp gọn không?",
            ],
            "keywords": ["trẻ em", "em bé", "ghế trẻ em", "người già", "người cao tuổi", "xe lăn"],
            "excluded_keywords": ["thú cưng", "chó", "mèo", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "child_elderly",
                "vehicle_type": "all",
                "canonical_answer": "Dạ trẻ em cần có người lớn đi cùng giám sát và tổng đài không cam kết xe có sẵn ghế trẻ em chuyên dụng ạ. Với xe lăn gấp gọn cho người cao tuổi, tài xế sẽ hỗ trợ cất gọn vào cốp xe ạ.",
                "source": "rag.md#SUP-01..07",
                "version": "v2",
                "approved": True,
            },
        },
        # 21. TRIP - Đi tỉnh và Sân bay
        {
            "id": "faq_interprovincial_and_airport",
            "document": "Quy định về chuyến xe đi tỉnh đường dài hoặc đi sân bay",
            "questions": [
                "Có đặt xe đi tỉnh được không?",
                "Xe có chở đi liên tỉnh không?",
                "Đặt xe ra sân bay cần lưu ý gì?",
            ],
            "keywords": ["đi tỉnh", "liên tỉnh", "đường dài", "sân bay", "Nội Bài", "Tân Sơn Nhất"],
            "excluded_keywords": ["thú cưng", "hủy chuyến", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "interprovincial_airport",
                "vehicle_type": "all",
                "canonical_answer": "Dạ tổng đài có hỗ trợ đặt xe đi sân bay và các chuyến xe liên tỉnh tùy thuộc phạm vi phục vụ ạ. Với chuyến đi sân bay hoặc đi tỉnh xa, mình nên đặt xe sớm để chủ động lịch trình ạ.",
                "source": "rag.md#TRIP-01..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 22. BILL - Xuất hóa đơn VAT
        {
            "id": "faq_invoice_and_receipt",
            "document": "Quy định về cung cấp biên nhận và xuất hóa đơn điện tử VAT",
            "questions": [
                "Có xuất hóa đơn đỏ công ty được không?",
                "Tôi muốn lấy hóa đơn VAT thì làm thế nào?",
                "Thời hạn yêu cầu xuất hóa đơn là bao lâu?",
            ],
            "keywords": ["hóa đơn", "hóa đơn VAT", "hóa đơn đỏ", "biên nhận", "mã số thuế", "7 ngày"],
            "excluded_keywords": ["thú cưng", "giá cước", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "invoice",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể yêu cầu xuất hóa đơn điện tử trong vòng 7 ngày kể từ khi kết thúc chuyến đi ạ. Mình vui lòng cung cấp tên công ty, mã số thuế, địa chỉ và email nhận hóa đơn cho bộ phận hỗ trợ ạ.",
                "source": "rag.md#BILL-01..06",
                "version": "v2",
                "approved": True,
            },
        },
        # 23. HELP - Đồ thất lạc & Khiếu nại
        {
            "id": "faq_lost_item_and_complaint",
            "document": "Hỗ trợ tìm đồ thất lạc trên xe và tiếp nhận khiếu nại dịch vụ",
            "questions": [
                "Quên đồ trên xe thì làm thế nào?",
                "Làm sao để tìm lại đồ bỏ quên trên taxi?",
                "Tôi muốn khiếu nại tài xế thì gọi số nào?",
            ],
            "keywords": ["quên đồ", "rơi đồ", "thất lạc", "đồ bỏ quên", "khiếu nại", "phản ánh"],
            "excluded_keywords": ["đặt xe", "giá cước", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "lost_item_complaint",
                "vehicle_type": "all",
                "canonical_answer": "Dạ nếu để quên đồ trên xe, mình liên hệ ngay tổng đài cung cấp số điện thoại đặt xe hoặc thời gian đi để em hỗ trợ liên hệ tài xế kiểm tra và hoàn trả đồ cho mình ạ.",
                "source": "rag.md#HELP-01..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 24. SAFE - Bảo mật & OTP
        {
            "id": "faq_security_and_privacy",
            "document": "Quy định bảo mật thông tin cá nhân và cảnh báo OTP",
            "questions": [
                "Đặt xe có cần đọc mã OTP không?",
                "Tổng đài có hỏi mật khẩu ngân hàng không?",
            ],
            "keywords": ["OTP", "mật khẩu", "lừa đảo", "bảo mật", "ngân hàng"],
            "excluded_keywords": ["hành lý", "điểm đến", "thay", "đổi"],
            "metadata": {
                "category": "policy",
                "sub_intent": "security",
                "vehicle_type": "all",
                "canonical_answer": "Dạ tổng đài không bao giờ yêu cầu khách hàng cung cấp mã OTP ngân hàng hay mật khẩu tài khoản ạ. Mọi thông tin chuyến đi đều được bảo mật tuyệt đối ạ.",
                "source": "rag.md#SAFE-01..07",
                "version": "v2",
                "approved": True,
            },
        },
        # 7. TIME - Đặt xe trước
        {
            "id": "faq_advance_booking_policy",
            "document": "Quy định về đặt xe trước và thời gian hẹn đón",
            "questions": [
                "Đặt xe trước tối đa bao lâu?",
                "Có được đặt xe trước 24 giờ không?",
                "Đặt xe trước mấy tiếng?",
                "Thời gian đón hẹn trước có cam kết chính xác không?",
            ],
            "keywords": ["đặt trước", "hẹn trước", "24 giờ", "30 phút", "đón trước"],
            "excluded_keywords": ["thú cưng", "giá cước", "hành lý"],
            "metadata": {
                "category": "policy",
                "sub_intent": "advance_booking",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể đặt xe trước tối đa 24 giờ so với giờ đón, và cần đặt sớm hơn giờ đón ít nhất 30 phút ạ. Giờ đón do hệ thống ghi nhận mang tính dự kiến tùy điều kiện giao thông ạ.",
                "source": "rag.md#TIME-01..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 11. EDIT - Thay đổi thông tin đặt xe
        {
            "id": "faq_edit_booking_policy",
            "document": "Quy định về thay đổi thông tin chuyến đi",
            "questions": [
                "Có thể đổi điểm đón sau khi đã đặt không?",
                "Tôi muốn đổi loại xe sau khi đặt thì làm thế nào?",
                "Có được đổi số điện thoại nhận xe không?",
            ],
            "keywords": ["thay đổi thông tin", "đổi điểm đón", "đổi loại xe", "đổi số điện thoại"],
            "excluded_keywords": ["thú cưng", "giá cước", "phí chờ"],
            "metadata": {
                "category": "policy",
                "sub_intent": "edit_booking",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể yêu cầu thay đổi điểm đón, loại xe hoặc số điện thoại liên hệ trước khi chuyến đi bắt đầu ạ. Tổng đài sẽ kiểm tra và xác nhận lại thông tin mới với mình ạ.",
                "source": "rag.md#EDIT-01..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 12. CANCEL - Quy định hủy chuyến
        {
            "id": "faq_cancel_trip_policy",
            "document": "Quy định về hủy chuyến xe qua tổng đài",
            "questions": [
                "Hủy chuyến có mất phí không?",
                "Tài xế nhận chuyến rồi hủy có sao không?",
                "Có được hủy chuyến khi xe chưa tới không?",
            ],
            "keywords": ["hủy chuyến", "phí hủy", "hủy cuốc", "miễn phí hủy"],
            "excluded_keywords": ["thú cưng", "thời gian chờ", "hành lý"],
            "metadata": {
                "category": "policy",
                "sub_intent": "cancel_policy",
                "vehicle_type": "all",
                "canonical_answer": "Dạ việc hủy chuyến trước khi khách lên xe được miễn phí hoàn toàn theo chính sách ạ. Mình có thể hủy chuyến ngay cả khi hệ thống đã phân công tài xế ạ.",
                "source": "rag.md#CANCEL-01..08",
                "version": "v2",
                "approved": True,
            },
        },
        # 20. ROUTE - Tuyến đường và các điểm dừng
        {
            "id": "faq_route_and_stopovers",
            "document": "Quy định về hành trình di chuyển và các điểm dừng trung gian",
            "questions": [
                "Có được chọn tuyến đường đi không?",
                "Yêu cầu đi đường vòng có được không?",
                "Có được ghé nhiều điểm dừng trên đường không?",
            ],
            "keywords": ["chọn đường", "tuyến đường", "đường vòng", "ghé nhiều điểm", "hành trình"],
            "excluded_keywords": ["thú cưng", "hủy chuyến", "bảo mật"],
            "metadata": {
                "category": "policy",
                "sub_intent": "route_policy",
                "vehicle_type": "all",
                "canonical_answer": "Dạ mình có thể trao đổi với tài xế về lộ trình mong muốn hoặc yêu cầu dừng ghé trung gian ạ. Nếu hành trình đi đường vòng phát sinh thêm quãng đường, cước sẽ được tính theo quãng đường thực tế ạ.",
                "source": "rag.md#ROUTE-01..08",
                "version": "v2",
                "approved": True,
            },
        },
    ]


    # Preserve broad answers and IDs, with scoped approved excerpts for one car.
    for chunk in chunks:
        metadata = chunk["metadata"]
        if chunk["id"] in {"faq_supported_vehicles", "faq_fares_and_pricing", "faq_luggage_policy"}:
            from src.services.vehicle_advice import asked_vehicles
            sentences = re.split(r"(?<=[.!?])\s+", metadata["canonical_answer"])
            for vehicle in ("oto_4_cho", "oto_7_cho"):
                scoped = [sentence for sentence in sentences if not any(v != vehicle for v in asked_vehicles(sentence))]
                if chunk["id"] == "faq_supported_vehicles":
                    label = "bốn" if vehicle == "oto_4_cho" else "bảy"
                    scoped = [f"Dạ tổng đài hỗ trợ ô tô {label} chỗ ạ."]
                if scoped:
                    metadata["answer_" + vehicle] = " ".join(scoped)
            metadata["version"] = "v3"
    return chunks


def main():
    parser = argparse.ArgumentParser(description="Ingest RAG policies from rag.md into JSON/Chroma")
    parser.add_argument(
        "--output",
        default="data/seed_data/policy_faqs.json",
        help="Path to output JSON file",
    )
    parser.add_argument(
        "--upsert",
        action="store_true",
        help="Directly upsert chunks into Chroma vector store",
    )
    args = parser.parse_args()

    chunks = build_all_rag_chunks()
    out_path = Path(args.output)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with open(out_path, "w", encoding="utf-8") as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)

    print(f"Generated {len(chunks)} FAQ chunks to {out_path}")

    # Validate chunks with chroma_faq_client
    chroma_faq_client.validate_chunks(chunks)
    print("Schema validation PASSED.")

    if args.upsert:
        count = chroma_faq_client.upsert_faq_policies(chunks)
        print(f"Successfully upserted {count} chunks into Chroma.")


if __name__ == "__main__":
    main()
