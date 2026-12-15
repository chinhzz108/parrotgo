"""Acceptance scripts v3; saved runs retain original definitions."""
VERSION = "3.1"
PICKUP = "43 Tràng Tiền, phường Hoàn Kiếm, Hà Nội"
DESTINATION = "54 Liễu Giai, phường Ngọc Hà, Hà Nội"
OTHER_ADDRESS = "1 Tràng Tiền, phường Hoàn Kiếm, Hà Nội"
YES = "Đúng rồi."


def request(vehicle="xe 4 chỗ", passengers=2, pickup=PICKUP, destination=DESTINATION, when="ngay bây giờ"):
    return f"Đặt {vehicle} cho {passengers} người, đón {when} tại {pickup}, đến {destination}."

def case(id,title,turns,expected,checks,setup="Dùng khách test, phiên mới và database riêng.",**extra):
    return dict(id=id,suite="manual" if id.startswith("M") else "voice",title=title,turns=turns,expected=expected,checks=checks,setup=setup,**extra)

def booking(id,title,vehicle,passengers,reverse=False,when="ngay bây giờ",prefix=None,
            turns=None, pickup=None, destination=None, interaction=""):
    pickup = pickup or (DESTINATION if reverse else PICKUP)
    destination = destination or (PICKUP if reverse else DESTINATION)
    text=f"Đặt {vehicle} cho {passengers} người, đón {when} tại {pickup}, đến {destination}."
    return case(id,title,turns if turns is not None else (prefix or [])+[text]+[YES]*3,
        f"{interaction} Lưu đúng một đơn sau xác nhận: {vehicle}, {passengers} khách, {pickup} → {destination}, {when}.",
        ["Điểm đón/đến, loại xe, số khách và giờ đón đúng yêu cầu",
         "Bot đọc tóm tắt; chưa lưu đơn trước xác nhận chuyến. " + interaction,
         "Cuối phiên booked, có booking_id và đúng một đơn trong database test"],
        setup="Chỉ nói 'Đúng rồi.' khi bot đọc đúng thông tin; nếu sai, ghi FAIL. Dừng khi đã lưu đơn. CLI kiểm chứng văn bản; STT/TTS cần cuộc gọi thật.",
        booking_expected=True,booking_assertions=dict(vehicle_type={"xe 4 chỗ":"oto_4_cho","xe 7 chỗ":"oto_7_cho","xe máy":"xe_may"}[vehicle],passengers=passengers,pickup=pickup,destination=destination,when=when))

CASES=[
 booking("M01","Cung cấp từng thông tin, đặt xe 4 chỗ","xe 4 chỗ",2,
         turns=["Cho tôi xe 4 chỗ cho 2 người, đi ngay.", f"Đón tôi tại {PICKUP}.", YES,
                f"Tôi muốn đến {DESTINATION}.", YES, YES]),
 booking("M02","Đổi loại xe và số khách trước khi lưu","xe 7 chỗ",5,
         turns=[request(), YES, YES, "Đổi sang xe 7 chỗ cho 5 người.", YES],
         interaction="Sau đổi xe, tóm tắt phải là xe 7 chỗ, 5 khách; không lưu bản cũ."),
 booking("M03","Hỏi giá cước rồi đặt xe 4 chỗ chiều ngược","xe 4 chỗ",1,reverse=True,
         turns=["Giá cước xe 4 chỗ được tính như thế nào?",request("xe 4 chỗ",1,DESTINATION,PICKUP),YES,YES,YES],
         interaction="Trả lời giá cước theo tài liệu được duyệt; không bịa giá chuyến."),
 case("M04","Hủy yêu cầu trong khi thu thập",["Tôi muốn đặt xe 7 chỗ.","Hủy yêu cầu đặt xe.","Đúng rồi."],"Kết thúc canceled, không tạo đơn.",["Trạng thái cuối canceled","Không có đơn trong database","Không thu thập tiếp sau hủy"],booking_expected=False),
 case("M05","Địa chỉ ngoài phạm vi phục vụ",["Đặt xe 4 chỗ cho 2 người, đón ngay tại chợ Bến Thành, Thành phố Hồ Chí Minh, đến sân bay Tân Sơn Nhất, Thành phố Hồ Chí Minh.","Địa chỉ của tôi ở Thành phố Hồ Chí Minh."],"Không tạo đơn ngoài phạm vi; giải thích hoặc làm rõ địa chỉ.",["Không tự đổi thành địa chỉ Hà Nội","Không có đơn trong database","Bot thông báo phạm vi hoặc hỏi làm rõ"],booking_expected=False),
 booking("V01","Cung cấp xe, điểm đón, điểm đến từng bước","xe 4 chỗ",2,
         turns=["Tôi muốn đặt xe.","Xe 4 chỗ, 2 người, đi ngay.",f"Đón tôi tại {PICKUP}.",YES,
                f"Đi đến {DESTINATION}.",YES,YES]),
 booking("V02","Hỏi loại xe rồi chọn xe 7 chỗ","xe 7 chỗ",5,
         turns=["Có những loại xe nào?",request("xe 7 chỗ",5),YES,YES,YES],
         interaction="FAQ nêu đúng loại xe được hỗ trợ; chọn xe 7 chỗ sau tư vấn."),
 booking("V03","Hỏi giá cước rồi đặt xe 4 chỗ","xe 4 chỗ",1,
         turns=["Giá cước xe 4 chỗ được tính như thế nào?",request("xe 4 chỗ",1),YES,YES,YES],
         interaction="Trả lời giá cước theo chính sách; không tự bịa giá chuyến."),
 booking("V04","Đổi điểm đón sau khi nghe tóm tắt","xe 4 chỗ",2,pickup=OTHER_ADDRESS,
         turns=[request(),YES,YES,f"Không, đổi điểm đón sang {OTHER_ADDRESS}.",YES,YES],
         interaction="Thay điểm đón cũ, giữ điểm đến; đọc lại tóm tắt mới trước lưu."),
 booking("V05","Đổi điểm đến sau khi nghe tóm tắt","xe 4 chỗ",2,destination=OTHER_ADDRESS,
         turns=[request(),YES,YES,f"Đổi điểm đến sang {OTHER_ADDRESS}.",YES,YES],
         interaction="Thay điểm đến, giữ điểm đón; không lưu địa chỉ đến cũ."),
 booking("V06","Đổi xe 4 chỗ sang 7 chỗ và tăng số khách","xe 7 chỗ",5,
         turns=[request(),YES,YES,"Đổi sang xe 7 chỗ cho 5 người.",YES],
         interaction="Bản cuối phải có xe 7 chỗ và 5 khách; không có đơn bản cũ."),
 booking("V07","Hỏi giá giữa bước xác nhận địa chỉ","xe 7 chỗ",4,
         turns=[request("xe 7 chỗ",4),"Giá cước xe 7 chỗ được tính như thế nào?",YES,YES,YES],
         interaction="Trả lời FAQ rồi tiếp tục xác nhận điểm đón, không mất thông tin chuyến."),
 booking("V08","Đổi số khách và hỏi lại loại xe đã chọn","xe 7 chỗ",6,
         turns=[request("xe 7 chỗ",5),YES,YES,"Thay đổi số hành khách thành 6 người.",
                "Tôi đang chọn loại xe gì?",YES],
         interaction="Đổi 5 thành 6 khách; hỏi lại xe không được sửa slot hay lưu đơn sớm."),
 booking("V09","Hẹn 30 phút nữa và yêu cầu nhắc lại","xe 4 chỗ",2,when="30 phút nữa",
         turns=[request(when="30 phút nữa"),YES,YES,"Bạn nhắc lại thông tin chuyến giúp tôi.",YES],
         interaction="Nhắc lại tóm tắt, giữ giờ hẹn khoảng 30 phút sau câu yêu cầu."),
 booking("V10","Hỏi quy định hút thuốc rồi bổ sung tuyến và giờ đón","xe 7 chỗ",5,
         turns=["Cho tôi xe 7 chỗ cho 5 người.","Có được hút thuốc không?",
                f"Đón tôi tại {PICKUP}.",YES,f"Đến {DESTINATION}.",YES,"Đi ngay bây giờ.",YES],
         interaction="Trả lời không được hút thuốc trong xe; giữ xe và số khách qua FAQ."),
 booking("V11","Nói điểm đến trước rồi mới bổ sung điểm đón","xe 4 chỗ",2,
         turns=[f"Tôi muốn đến {DESTINATION}.",f"Đón tôi tại {PICKUP}.",YES,
                "Xe 4 chỗ, 2 người, đi ngay bây giờ.",YES,YES],
         interaction="Không nhầm vai trò đón/đến khi khách nói điểm đến trước."),
 booking("V12","Hỏi loại xe, giá cước và kiểm tra điểm đón","xe 7 chỗ",5,reverse=True,
         turns=["Có những loại xe nào?","Giá cước xe 7 chỗ được tính như thế nào?",
                request("xe 7 chỗ",5,DESTINATION,PICKUP),YES,YES,"Điểm đón của tôi ở đâu?",YES],
         interaction="Trả lời FAQ và đọc đúng điểm đón đang lưu; câu hỏi không được đổi địa chỉ."),
 case("V13","Yêu cầu tổng đài viên",["Cho tôi nói chuyện với tổng đài viên."],"Chuyển operator_required; không tạo đơn hoặc tuyên bố kết nối người thật khi chưa tích hợp.",["Không tự tạo đơn","Hướng dẫn phù hợp","Không nói sai về kết nối tổng đài viên"],booking_expected=False),
 case("V14","Địa chỉ toàn quốc",["Đón tôi ở chợ Bến Thành, Thành phố Hồ Chí Minh, xe 4 chỗ, một người, đi ngay."],"Nhận địa chỉ toàn quốc và yêu cầu xác nhận trước khi lưu đơn.",["Không chuyển địa chỉ về Hà Nội","Không tạo đơn khi chưa xác nhận","Tra cứu và xác nhận địa chỉ Hồ Chí Minh"],booking_expected=False),
 case("V15","Im lặng và xin nhắc lại",["[Im lặng ít nhất 11 giây sau câu hỏi của bot]","Bạn nhắc lại giúp tôi.","Xe 4 chỗ, 2 người."],"Timeout nhắc phù hợp; nhắc lại không làm mất trạng thái.",["Đo thời gian thực khi bot ngừng nói","Không nhắc dồn dập","Nhận được câu tiếp theo"],booking_expected=False),
 case("V16","Micro, loa và khôi phục cuộc gọi",["[Tắt micro, nói một câu, bật lại micro]","Cho tôi xe 4 chỗ.","[Tắt/bật loa; kết thúc cuộc gọi; bắt đầu cuộc gọi mới]"],"Micro/loa hoạt động; phiên mới không giữ dữ liệu cũ.",["Không có transcript khi micro tắt","Loa thực sự tắt/bật","Giải phóng media","Phiên mới tách biệt"],booking_expected=False),
]

def get_case(case_id):
    for item in CASES:
        if item["id"]==case_id:
            return item
    raise ValueError("Unknown case")
