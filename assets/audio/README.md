# Nhạc chờ

Đặt file có quyền sử dụng tại `assets/audio/hold.wav`, WAV mono hoặc stereo PCM16 không rỗng.
File được đóng gói trong image tại `/app/assets/audio/hold.wav`, ngoài volume dữ liệu.
Không tạo nhạc giả thay file người dùng. Production chưa sẵn sàng nếu chưa có file này.

Chuyển định dạng: `ffmpeg -i input.mp3 -ac 2 -ar 24000 -c:a pcm_s16le assets/audio/hold.wav`.
Kiểm tra: `python -m src.cli.production check-audio --path assets/audio/hold.wav`.
