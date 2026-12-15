# Xuất biểu đồ kiến trúc

- `architecture_diagrams.pdf`: 7 trang, mỗi trang một sơ đồ, kích thước theo nội dung để tránh cắt hình.
- `diagram-01` đến `diagram-07`: lần lượt tương ứng mục 1 đến 7 trong `architecture_diagram.md`.
- `.png`: chèn vào Word, PowerPoint hoặc Markdown.
- `.svg`: ảnh vector để phóng lớn mà không vỡ nét.
- `.pdf`: từng sơ đồ riêng, chữ và đường nét dạng vector.
- `.mmd`: mã nguồn Mermaid riêng cho từng sơ đồ.

## Xuất lại sau khi sửa

Chạy trong PowerShell tại thư mục dự án `E:\ParrotGo`:

```powershell
node scripts/export-architecture-diagrams.mjs
python scripts/merge-architecture-pdf.py
```

Công cụ đọc 7 khối Mermaid trong `architecture_diagram.md` và cập nhật ảnh/PDF.
Trên máy này các thư viện đã được cài trong `.tmp`, dùng Chrome có sẵn.
Nếu Chrome ở vị trí khác, đặt `$env:CHROME_PATH` trước khi chạy.

Nếu `.tmp` đã được dọn hoặc chuyển sang máy mới, cài lại:

```powershell
$env:PUPPETEER_SKIP_DOWNLOAD = 'true'
npm.cmd install --prefix .tmp/diagram-tools --cache .tmp/npm-cache --no-audit --no-fund @mermaid-js/mermaid-cli@11.16.0
python -m pip install --target .tmp/diagram-python pypdf pymupdf
```

## Xuất một sơ đồ bằng Mermaid CLI

```powershell
npx -p @mermaid-js/mermaid-cli mmdc -i diagram-01.mmd -o diagram-01.png -s 2
npx -p @mermaid-js/mermaid-cli mmdc -i diagram-01.mmd -o diagram-01.pdf --pdfFit
```

Đường dẫn đầu vào phải trỏ tới file `.mmd` muốn xuất. Cách gọi CLI được mô tả trong
[tài liệu Mermaid CLI chính thức](https://github.com/mermaid-js/mermaid-cli).
