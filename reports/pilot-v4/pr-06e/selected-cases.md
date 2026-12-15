# PR-06E — 30 ca được chọn (batch-01)

Nguồn: 75 câu audit do người kiểm thử soạn (`eval/address/cases.cli-audit-unlabeled.jsonl`, không phải lời khách thật). Lựa chọn lưu ở `eval/address/batches/batch-01.json`; CSV điền nhãn là `eval/address/labeling-batch-01.csv`.

**Chưa có đáp án nào.** `address_group` và `dataset_split` chỉ là đề xuất để lấy mẫu; người duyệt được sửa. Không dùng kết quả Vietmap để gợi ý nhãn.

Phân bổ theo nhóm: admin_old 4, duplicate_name 4, entrance 6, house_number 6, landmark 3, other 2, poi 5. Split: development 24, holdout 6 (~20%).

Nguyên tắc chọn:
- Phủ đủ các nhóm khó mà evaluator đo riêng: số nhà, cổng/sảnh, địa danh hoặc địa giới cũ, trùng tên, POI.
- Có ca phủ định (`cli-fake`, `cli-conflict`) để đo NOT_FOUND/HANDOFF.
- Các câu gần giống nhau xếp cùng split để tránh rò: `cli-old_admin` và `cli-new_admin`; `cli-house` và `cli-typo`.

| # | case_id | Lời nói | Nhóm đề xuất | Split | Lý do khó |
|---:|---|---|---|---|---|
| 1 | `cli-house` | 12 Cầu Giấy, Hà Nội | house_number | development | số nhà + tên đường trùng tên quận (Cầu Giấy) |
| 2 | `cli-alley` | số 8 ngách 12 ngõ 68 Cầu Giấy, Hà Nội | house_number | development | số nhà trong ngách/ngõ nhiều cấp |
| 3 | `cli-fraction` | 12/3A Nguyễn Trãi, Hà Nội | house_number | holdout | số nhà dạng phân số 12/3A |
| 4 | `cli-typo` | 12 Cầu Giấyy, Hà Nọi | house_number | development | lỗi chính tả STT (Giấyy, Nọi) |
| 5 | `cli-range_house` | số 12-14 Cầu Giấy, Hà Nội | house_number | development | số nhà dạng khoảng 12-14 |
| 6 | `cli-regional_word` | hẻm 5 ngách 12 phố Tôn Đức Thắng, Hà Nội | house_number | development | từ địa phương 'hẻm' ở Hà Nội |
| 7 | `cli-industrial` | cổng số 2 khu công nghiệp Bắc Thăng Long, Hà Nội | entrance | development | cổng đánh số của khu công nghiệp |
| 8 | `cli-airport` | sảnh A tầng 2 nhà ga T2 sân bay Nội Bài | entrance | development | sảnh/tầng/nhà ga trong sân bay |
| 9 | `cli-hospital` | cổng cấp cứu Bệnh viện Bạch Mai, Hà Nội | entrance | holdout | cổng cấp cứu của bệnh viện lớn |
| 10 | `cli-university` | cổng Trần Đại Nghĩa Đại học Bách Khoa Hà Nội | entrance | development | cổng theo tên đường của trường |
| 11 | `cli-apartment` | sảnh R1 Royal City, 72A Nguyễn Trãi, Hà Nội | entrance | development | sảnh tòa nhà + số nhà khu đô thị |
| 12 | `cli-park` | cổng phía Trần Nhân Tông công viên Thống Nhất, Hà Nội | entrance | development | cổng theo hướng phố của công viên |
| 13 | `cli-old_admin` | 15 Tràng Tiền, quận Hoàn Kiếm, Hà Nội | admin_old | development | địa giới cũ (quận Hoàn Kiếm) |
| 14 | `cli-new_admin` | 15 Tràng Tiền, phường Hoàn Kiếm, Hà Nội | admin_old | development | địa giới mới (phường Hoàn Kiếm); cùng split với cli-old_admin |
| 15 | `cli-old_province` | thành phố Bắc Giang, tỉnh Bắc Giang | admin_old | holdout | tỉnh cũ đã sáp nhập (Bắc Giang) |
| 16 | `cli-historical_alias` | Big C Thăng Long, Hà Nội | admin_old | development | tên thương mại cũ (Big C Thăng Long) |
| 17 | `cli-generic_chain` | Vincom | duplicate_name | development | chuỗi không có chi nhánh (Vincom) |
| 18 | `cli-coffee_chain` | Highlands Coffee, Hà Nội | duplicate_name | holdout | chuỗi nhiều điểm trong cùng thành phố |
| 19 | `cli-ambiguous_city` | đường Nguyễn Huệ | duplicate_name | development | tên đường có ở nhiều tỉnh, thiếu thành phố |
| 20 | `cli-duplicate_ward` | xã Tân Phú | duplicate_name | development | tên xã trùng nhiều tỉnh |
| 21 | `cli-hospital_branch` | Bệnh viện K cơ sở Tân Triều, Hà Nội | poi | development | bệnh viện nhiều cơ sở |
| 22 | `cli-number_name` | bệnh viện 108, Hà Nội | poi | holdout | tên POI là số (Bệnh viện 108) |
| 23 | `cli-bus_station` | bến xe Mỹ Đình, Hà Nội | poi | development | bến xe |
| 24 | `cli-mall` | Vincom Mega Mall Royal City | poi | development | TTTM tên dài |
| 25 | `cli-building_floor` | tầng 30 tòa Lotte Center, 54 Liễu Giai, Hà Nội | poi | development | tầng trong tòa nhà + số nhà |
| 26 | `cli-lake` | Hồ Gươm | landmark | development | địa danh không có địa chỉ |
| 27 | `cli-relative` | đối diện cổng Bệnh viện Việt Đức, Hà Nội | landmark | development | vị trí tương đối (đối diện cổng) |
| 28 | `cli-intersection` | ngã tư Nguyễn Trãi và Khuất Duy Tiến, Hà Nội | landmark | holdout | ngã tư hai đường |
| 29 | `cli-fake` | số 999999 đường Không Tồn Tại XYZ, Hà Nội | other | development | địa chỉ không tồn tại |
| 30 | `cli-conflict` | sân bay Nội Bài, Thành phố Hồ Chí Minh | other | development | POI và tỉnh mâu thuẫn |

## 45 câu không chọn

Có thể dùng để bổ sung khi một ca trong batch bị `disputed`:
- Nhóm toạ độ/định dạng đặc biệt (`cli-coordinates`, `cli-dms`, `cli-gps_link`, `cli-plus_code`).
- Nhóm ngoài vùng (`cli-south`, `cli-foreign`, `cli-far_north`).
- Nhóm CRM (`cli-crm`).
- Một số POI và địa danh thông thường.

Batch đầu không lấy các nhóm này vì không phải trọng tâm của đợt Vietmap live nhỏ (resolver chưa xử lý hoặc không gọi provider).
