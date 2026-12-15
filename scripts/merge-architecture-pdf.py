"""Merge the exported diagrams and render a contact sheet for visual review."""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / '.tmp' / 'diagram-python'))
from pypdf import PdfReader, PdfWriter
import pymupdf

out = ROOT / 'outputs' / 'architecture-diagrams'
writer = PdfWriter()
for source in sorted(out.glob('diagram-*.pdf')):
    writer.append(source)
writer.add_metadata({'/Title': 'ParrotGo - Architecture diagrams'})
target = out / 'architecture_diagrams.pdf'
with target.open('wb') as stream:
    writer.write(stream)
reader = PdfReader(target)
assert len(reader.pages) == 7, f'Expected 7 pages, got {len(reader.pages)}'
review = pymupdf.open(target)
contact = pymupdf.open()
sheet = contact.new_page(width=1200, height=2100)
for i, page in enumerate(review):
    assert page.get_text().strip(), f'Empty text on page {i + 1}'
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(0.6, 0.6))
    sheet.insert_image(pymupdf.Rect(15, i * 300 + 15, 1185, (i + 1) * 300 - 15), pixmap=pixmap)
scratch = ROOT / '.tmp' / 'diagram-review.png'
sheet.get_pixmap().save(scratch)
print(f'Validated PDF: {len(reader.pages)} pages. Preview: {scratch}')
