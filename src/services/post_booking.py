"""Limited, read-only support after a booking request is committed.

It never runs the booking graph, never writes to the database and never states a driver, ETA, fare
or dispatch result that the system does not have. Changes and cancellations go to a human operator."""
import re
import unicodedata

_PATTERNS = (
    ("human", r"nhân viên|tổng đài|người thật|gặp người|operator|human|agent|real person"),
    ("cancel", r"\bhủy\b|\bhuỷ\b|\bcancel\b"),
    ("change", r"\bđổi\b|\bsửa\b|\bthay\b|\bchange\b|\bupdate\b|\bmodify\b"),
    ("status", r"tài xế|lái xe|bao giờ|khi nào|mấy phút|bao lâu|đến chưa|tới chưa|có đến|trạng thái|"
               r"giá|bao nhiêu tiền|thanh toán|biển số|\bdriver\b|\bwhen\b|\beta\b|\bstatus\b|\bfare\b|"
               r"\bprice\b|\bpay|\barriv|how long"),
    ("confirm", r"^(?:dạ|vâng|ừ|ok|okay|đúng|có|yes|yeah|correct|right)(?:[\s,.!]+(?:rồi|ạ|nhé|đặt đi|luôn))*[\s.!]*$"),
)


def classify(text):
    t = unicodedata.normalize("NFC", str(text or "")).strip().lower()
    for kind, pattern in _PATTERNS:
        if re.search(pattern, t):
            return kind
    return "other"


def booking_record(db, booking_id):
    if not booking_id:
        return None
    with db.get_connection() as conn:
        row = conn.execute("SELECT booking_id, customer_reference, status, dispatch_status FROM bookings WHERE booking_id=?",
                           (booking_id,)).fetchone()
    return dict(row) if row else None


_VI = {
    "confirm": "Dạ yêu cầu của mình đã được lưu rồi ạ, em không tạo thêm đơn mới. Mã đơn là {id}.",
    "status": ("Dạ yêu cầu mã {id} {state}. Nhân viên điều phối sẽ xác nhận khả năng phục vụ; "
               "hiện em chưa có thông tin tài xế, thời gian xe đến hay giá cuối cùng ạ."),
    "change": ("Dạ đơn mã {id} đã được lưu nên em không tự sửa được, và em chưa chuyển máy trực tiếp được ạ. "
               "Mình báo nhân viên khi được liên hệ xác nhận đơn, hoặc gọi lại để gặp nhân viên nhé."),
    "cancel": ("Dạ đơn mã {id} đã được lưu nên em không tự hủy được, và em chưa chuyển máy trực tiếp được ạ. "
               "Mình báo nhân viên khi được liên hệ xác nhận đơn, hoặc gọi lại để gặp nhân viên nhé."),
    "human": ("Dạ em chưa chuyển máy trực tiếp được ạ. Nhân viên điều phối sẽ xác nhận đơn mã {id}; "
              "mình cần gặp nhân viên ngay thì gọi lại giúp em nhé."),
    "other": "Dạ yêu cầu mã {id} đã được lưu. Em có thể báo trạng thái đơn; việc đổi hoặc hủy đơn do nhân viên xử lý ạ.",
    "saved": "đã được lưu và đang chờ nhân viên xác nhận",
    "missing": "Dạ em chưa tra được trạng thái đơn của mình. Mình gọi lại để gặp nhân viên giúp em nhé.",
}
_EN = {
    "confirm": "Your request is already saved; I have not created another one. Your request ID is {id}.",
    "status": ("Request {id} {state}. An operator will confirm whether a ride is available; "
               "I don't have a driver, arrival time or final fare yet."),
    "change": ("Request {id} is already saved, so I can't change it myself, and I can't transfer the call. "
               "Please tell the operator when they contact you to confirm it, or call back to reach one."),
    "cancel": ("Request {id} is already saved, so I can't cancel it myself, and I can't transfer the call. "
               "Please tell the operator when they contact you to confirm it, or call back to reach one."),
    "human": ("I can't transfer the call. An operator will confirm request {id}; "
              "if you need one right away, please call back."),
    "other": "Request {id} is saved. I can tell you its status. Changes and cancellations are handled by an operator.",
    "saved": "is saved and waiting for an operator to confirm it",
    "missing": "I couldn't look up your request status. Please call back to reach an operator.",
}


FOLLOW_UP_KINDS = ("change", "cancel", "human")
_RECORDED = {
    "vi": {"change": "đổi thông tin", "cancel": "hủy đơn", "human": "gặp nhân viên",
           "text": ("Dạ em đã ghi nhận yêu cầu {what} cho đơn mã {id} ạ. Nhân viên sẽ xem yêu cầu này; "
                    "{effect} Em chưa chuyển máy trực tiếp được ạ.")},
    "en": {"change": "change", "cancel": "cancellation", "human": "staff", "text": (
        "I've recorded your {what} request for booking {id}. An operator will review it; {effect} "
        "I can't transfer the call.")},
}
_EFFECT = {
    "vi": {"change": "đơn chưa thay đổi cho tới khi nhân viên xử lý.", "cancel": "đơn chưa bị hủy cho tới khi nhân viên xử lý.",
           "human": "đơn vẫn giữ nguyên."},
    "en": {"change": "the booking stays as it is until they handle it.", "cancel": "the booking is not canceled until they handle it.",
           "human": "the booking stays as it is."},
}


def post_booking_reply(text, booking, language="vi", *, recorded=None, kind=None):
    """Return (kind, reply). ``booking`` is the committed row; the reply only states what it contains.

    ``recorded`` is True only after a follow-up task was committed; otherwise the reply never claims it was."""
    words = _EN if language == "en" else _VI
    kind = kind or classify(text)
    if booking and booking.get("status") == "canceled" and booking.get("customer_reference"):
        # P2: only an operator's committed cancellation produces this state.
        return kind, (f"Booking {booking['customer_reference']} has been canceled by our staff." if language == "en"
                      else f"Dạ đơn mã {booking['customer_reference']} đã được nhân viên hủy ạ.")
    if (not booking or booking.get("status") != "confirmed" or not booking.get("customer_reference")
            or booking.get("dispatch_status") not in {"not_integrated", "pending"}):
        # Any other state is not something this assistant can describe reliably.
        return kind, words["missing"]
    if recorded and kind in FOLLOW_UP_KINDS:
        lang = "en" if language == "en" else "vi"
        table = _RECORDED[lang]
        return kind, table["text"].format(what=table[kind], id=booking["customer_reference"], effect=_EFFECT[lang][kind])
    # Customers only ever see the persisted PG reference, never the internal booking UUID.
    return kind, words[kind].format(id=booking["customer_reference"], state=words["saved"])
