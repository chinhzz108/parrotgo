# Đồng bộ main GitHub và giữ bản sửa xác nhận địa chỉ

Thời điểm: 18/10/2026 21:14, giờ Việt Nam (UTC+7). Tên file: `2026-10-18-2114-dong-bo-main-giu-sua-xac-nhan.md`.

## Yêu cầu và mục tiêu

Gộp code mới trên GitHub và chuẩn bị push lại main, giữ hành vi sửa lỗi trong [báo cáo 20:50](2026-10-18-2050-sua-xac-nhan-dia-chi-nhieu-y.md). Không force-push hoặc bỏ lịch sử remote.

## Hành vi trước và sau

Khi kiểm tra, main local đã có merge commit `9df5e0934`, kết hợp commit local `b53d086bd` và main GitHub `e4c3519b7`. Sau `git fetch origin`, kết quả `git rev-list --left-right --count HEAD...origin/main` là `2 0`: không còn commit remote cần gộp. Có thể push fast-forward lịch sử đã merge.

Bản sửa nhận đồng ý tự nhiên, xác nhận địa chỉ trong câu nhiều ý, lựa chọn AddressBridge và guard reference/revision vẫn giữ nguyên. Code landing mới từ GitHub vẫn có trong merge.

## File/module đã thay đổi

Tác vụ này chỉ thêm báo cáo và bằng chứng JUnit mới: [nhóm hồi quy](../../reports/merge-main-20261018-pytest.xml), [landing](../../reports/merge-main-20261018-ui.xml), [chạy lại voice và xác nhận](../../reports/merge-main-20261018-rerun.xml). Không sửa code ứng dụng hoặc test.

## Quyết định kỹ thuật và lý do

Dùng lịch sử merge đã có; không rebase, reset hoặc chọn toàn bộ ours/theirs. `git merge-base --is-ancestor origin/main HEAD` thành công. `git diff b53d086bd HEAD --quiet -- src/core src/services tests/test_address_confirmation_once.py` trả 0, chứng minh code core/service và test hồi quy bản sửa không bị merge thay đổi. Giữ thư mục chưa theo dõi `outputs/review-cache-template-20261012/` ngoài commit.

## Kiểm thử

Dùng `.venv/Scripts/python.exe`, đặt `LLM_MODE=mock`, `MAP_MODE=mock`, `RAG_ENABLED=false`, `PARROTGO_DISABLE_DOTENV=1`, SQLite riêng dưới `.tmp/` trước import. `tests/conftest.py` tiếp tục cô lập provider, DB và chặn kết nối live.

- `python -m pytest tests/test_address_confirmation_once.py tests/test_addressbridge_booking.py tests/test_bot_conversation_fixes.py tests/test_prod03_journeys.py tests/test_model_understanding.py tests/test_voice_controller.py tests/test_voice_streaming.py tests/test_conversation_experience.py tests/test_booking_suggestions.py tests/test_nlu_recovery.py tests/test_cerebras_nlu.py tests/test_web_contract.py -q -o cache_dir=.tmp/pytest-cache-merge-20261018 --basetemp=.tmp/merge-20261018 --junitxml=reports/merge-main-20261018-pytest.xml`: 315 passed, 1 failed, 68,93 giây. Test `test_playback_does_not_wait_for_ui_publish` bị IndexError sau thời gian chờ 25 ms.
- Chạy lại `python -m pytest tests/test_voice_controller.py tests/test_address_confirmation_once.py -q -o cache_dir=.tmp/pytest-cache-merge-rerun --basetemp=.tmp/merge-rerun-20261018 --junitxml=reports/merge-main-20261018-rerun.xml`: 73 passed, 20,31 giây, gồm test vừa lỗi. Kết quả phù hợp lỗi nhạy thời gian; không sửa/skip assertion để làm xanh.
- `python -m pytest tests/test_public_ui.py -q -o cache_dir=.tmp/pytest-cache-merge-ui --basetemp=.tmp/merge-ui-20261018 --junitxml=reports/merge-main-20261018-ui.xml`: 9 passed, 2,50 giây.
- `node tests/test_landing_motion.cjs`: exit 0.
- `python scripts/check_change_reports.py --base origin/main`: báo cáo đã commit hợp lệ trước khi thêm báo cáo này. Báo cáo mới được kiểm tra trực tiếp bằng `validate_report` trước commit.
- `git diff --check origin/main HEAD -- src tests docs`: đạt trước khi thêm báo cáo. Kiểm tra toàn diff phát hiện trailing whitespace trong log kiểm thử đã commit từ tác vụ trước; không sửa bằng chứng lịch sử.
- Không chạy lại toàn suite vì không thay đổi code; kết quả toàn suite và 32 lỗi Bash môi trường đã đối chiếu nền nằm trong báo cáo 20:50. Không kiểm thử provider/âm thanh live hoặc xác minh triển khai production trong tác vụ này.

## Ảnh hưởng tương thích, dữ liệu và cấu hình

Không đổi HTTP API, schema database, provider, seed, cấu hình hoặc lệnh chạy. Giữ nguyên lịch sử hai phía và code sửa lỗi local. Push main có thể kích hoạt quy trình CI/build/deploy hiện có; không sửa cấu hình quy trình đó.

## Hạn chế còn lại và cách hoàn tác

Một test voice từng lỗi trong lượt đầu và đạt khi chạy lại; chưa khẳng định tính ổn định thời gian trên mọi môi trường. Test offline không chứng minh hành vi cuộc gọi production. Trạng thái push thực tế được thông báo khi bàn giao sau lệnh push và đối chiếu remote; báo cáo này ghi kiểm chứng trước push.

Nếu cần hoàn tác riêng tác vụ, revert commit bổ sung báo cáo/bằng chứng này. Không reset main hoặc hoàn tác merge/code sửa xác nhận địa chỉ. Giữ các bằng chứng kiểm thử cũ.
