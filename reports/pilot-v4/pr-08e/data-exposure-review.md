# PR-08E — Rà soát lộ dữ liệu khách `parrotgo_data_user/`

# ⚠️ SECURITY REVIEW REQUIRED

Không in, không chép và không lưu nội dung dữ liệu khách vào báo cáo, log hay artifact. Chỉ dùng metadata, số đếm và tên file.

## 1. Bằng chứng (đọc GitHub bằng tài khoản `gh` của người dùng, chỉ đọc)

| Mục | Kết quả |
|---|---|
| Commit đưa dữ liệu vào | `ac55fc4` (2026-10-16 07:26 UTC, "sửa lỗi file nặng"); là commit duy nhất chạm thư mục trên `main` |
| Độ hiển thị repo `nvuoc/parrotgo` | **PUBLIC** (`isPrivate=false`); 0 fork, 0 star; tạo 2026-09-25 |
| Workflow Docker trên main | `ac55fc4`: failure (không publish). `37dc65a` (07:45 UTC): **`tests` success, `build-and-push` success** |
| `.dockerignore` của main | **Không** loại `parrotgo_data_user/` |
| Build context của main (kiểm offline, `FROM scratch`, chỉ liệt kê tên file) | **Có đủ 7 file dữ liệu khách**, 456 file tổng |
| Build context của bản tích hợp `f88094f` | **0** file dữ liệu khách, 531 file tổng; 0 file `.env` |
| Package GHCR | Không đọc được độ hiển thị (token thiếu scope `read:packages`). Không pull image |
| Branch protection `main` | `protected=false` |

**Kết luận:**
- Dữ liệu khách (tên, số điện thoại, lời thoại) đã **công khai** trong lịch sử Git của một repo public từ `ac55fc4`.
- Rất có thể dữ liệu nằm trong image `ghcr.io/nvuoc/parrotgo` các tag `main`, `latest`, `sha-37dc65a`, và tag `deploy-main` (VPS polling). Context của commit đó chứa dữ liệu và job build đã thành công.
- Chưa xác nhận package có public hay không.

## 2. Đã làm trong sandbox

- `.dockerignore` loại `parrotgo_data_user/` (PR-08D). Đã kiểm bằng build context offline.
- CI: `scripts/check_secrets.py` làm fail build nếu `.dockerignore` thiếu dòng này, hoặc nếu có file `.env`/khóa bị track.
- Không xóa hay sửa dữ liệu; không rewrite lịch sử; không force-push; không chép dữ liệu sang staging.

**Ghi chú minh bạch về thao tác kiểm tra:**
1. Để dựng build context của bản tích hợp, tôi dùng `git checkout-index` vào scratchpad của phiên. Bước này tạm thời chép cả thư mục dữ liệu (vốn đang được track) ra đĩa local; tôi xóa ngay sau khi đo.
2. BuildKit đã lưu context của main (có dữ liệu) vào cache local. Tôi đã xóa các bản ghi cache `source.local` (`docker builder prune --filter type=source.local`, khoảng 208 MB, gồm cả cache context cũ của dự án khác; đây là cache, tạo lại được).
3. Danh sách tên file (không có nội dung) nằm trong scratchpad của phiên.

## 3. Bước cô lập đề xuất (chủ repo/chủ dự án thực hiện, theo thứ tự)

1. **Ngay lập tức:**
   - chuyển `nvuoc/parrotgo` sang **private**, hoặc tạm khóa truy cập;
   - kiểm tra package GHCR; nếu public thì chuyển private.
2. **Image:** gỡ (hoặc chuyển private) các phiên bản GHCR build từ `37dc65a` trở đi, gồm cả `deploy-main`. Build lại từ một commit đã có `.dockerignore` mới trước khi VPS kéo về. Kiểm tra VPS đang chạy image nào.
3. **Đánh giá sự cố:** xác định số khách bị ảnh hưởng (theo số đếm: khoảng 16 số điện thoại khác nhau, 7 booking, 90 cuộc gọi, 1127 dòng hội thoại) và nghĩa vụ thông báo theo quy định bảo vệ dữ liệu cá nhân áp dụng. Việc này do bộ phận phụ trách quyết định.
4. **Lịch sử Git** (chủ repo tự làm; tôi không làm):
   - commit mới bỏ track thư mục và thêm vào `.gitignore`;
   - xóa khỏi lịch sử bằng `git filter-repo --path parrotgo_data_user --invert-paths`, rồi force-push có phối hợp;
   - yêu cầu GitHub Support xóa cache/ref và các view của commit cũ;
   - mọi người clone lại;
   - kiểm tra fork (hiện là 0).
5. **Lưu trữ:** chuyển dữ liệu gốc vào kho nội bộ có kiểm soát truy cập, có chính sách lưu trữ. Không xóa trước khi có chính sách và phê duyệt.
6. **Phòng ngừa:**
   - bật branch protection (required checks `tests`, `change-reports`);
   - giữ bước `check_secrets.py`;
   - cân nhắc bật GitHub secret scanning và push protection.
