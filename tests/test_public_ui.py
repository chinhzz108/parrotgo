"""Public pages remain independent of voice/session initialization."""

from pathlib import Path
from html.parser import HTMLParser

from fastapi.testclient import TestClient
from src.web.application import create_app


STATIC = Path(__file__).resolve().parents[1] / "src/web/static"


class PageStructure(HTMLParser):
    def __init__(self):
        super().__init__()
        self.ids = []
        self.scripts = []
        self.inputs = {}
        self.stack = []
        self.errors = []
        self.meta = {}
        self.links = {}

    def handle_starttag(self, tag, attrs):
        if tag not in {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "param", "source", "track", "wbr"}:
            self.stack.append(tag)
        attrs = dict(attrs)
        if tag == "meta":
            self.meta[attrs.get("property", attrs.get("name"))] = attrs.get("content")
        if tag == "link":
            self.links.setdefault(attrs.get("rel"), []).append(attrs.get("href"))
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "script":
            self.scripts.append(attrs.get("src", ""))
        if tag == "input" and "id" in attrs:
            self.inputs[attrs["id"]] = attrs

    def handle_endtag(self, tag):
        if not self.stack or self.stack[-1] != tag:
            self.errors.append((tag, self.getpos()))
        else:
            self.stack.pop()

    def handle_startendtag(self, tag, attrs):
        self.handle_starttag(tag, attrs)
        if self.stack and self.stack[-1] == tag:
            self.handle_endtag(tag)


def test_landing_public_and_does_not_initialize_call():
    with TestClient(create_app()) as client:
        response = client.get("/gioi-thieu")
        assert response.status_code == 200
        assert "Đặt xe bằng một" in response.text
        assert "chưa tích hợp điều phối tài xế thực" in response.text
        assert "/dashboard" not in response.text
        page = PageStructure()
        page.feed(response.text)
        assert page.scripts == [
            '/static/js/page-transition.js?v=20261016_transition_v3',
            '/static/js/motion.js?v=20261018_premium_v1',
        ]
        motion = (STATIC / 'js/motion.js').read_text(encoding='utf-8')
        assert 'fetch(' not in motion and 'LivekitClient' not in motion
        assert client.get("/").status_code == 200


def test_landing_capability_explorer_keeps_the_five_scenarios():
    text = (STATIC / "landing.html").read_text(encoding="utf-8")
    titles = ["Đổi ý? Cứ nói ngay", "Tên địa điểm khó đọc, vẫn có cách tìm",
              "Quen địa chỉ cũ? ParrotGo hỗ trợ đối chiếu", "Hỏi ngay trong lúc đặt xe",
              "Bổ sung từng ý, xác nhận trọn chuyến"]
    for index, title in enumerate(titles, 1):
        assert f'id="scene-title-{index}">{title}</h3>' in text
        assert f'role="tab" id="tab-{index}" aria-controls="scene-{index}"' in text
        assert f'role="tabpanel" id="scene-{index}" aria-labelledby="tab-{index}"' in text
    explorer = _section(text, "kha-nang")
    assert explorer.count('role="tab" ') == 5 and explorer.count('aria-selected="true"') == 1
    assert explorer.count('class="scene-steps"') == 5 and explorer.count('class="scene-outcome"') == 5
    # Technical steps stay one click away: each scene keeps them inside a closed disclosure.
    assert explorer.count('<details class="tech">') == 5 and "<details class=\"tech\" open" not in explorer
    assert 'Mô phỏng minh hoạ · Hội thoại rút gọn, không phải bản ghi cuộc gọi thật' in text
    assert 'Trúc Bạch → Ba Đình' in text
    assert 'lốt te mon ·' not in text  # variants are distinct tokens, not one text block
    assert '<span class="tok">lốt te mon</span>' in text
    assert 'Chưa xác minh vị trí' in text and 'chưa tự chọn' in text
    assert '\ufffd' not in text and 'T?nh hu?ng' not in text


def test_call_modes_and_unique_dom_ids():
    for name in ("index.html", "dashboard.html", "landing.html"):
        page = PageStructure()
        page.feed((STATIC / name).read_text(encoding="utf-8"))
        assert len(page.ids) == len(set(page.ids)), name
        assert not page.errors and not page.stack, (name, page.errors, page.stack)
        if name == "index.html":
            assert 'href="https://c4-app-t016.parrotgo.me">Tìm hiểu về ParrotGo</a>' in (STATIC / name).read_text(encoding="utf-8")
            assert "start-typed" not in page.inputs and "start-voice" not in page.inputs
            assert page.inputs["input-phone"]["inputmode"] == "numeric"
            assert page.inputs["input-name"]["maxlength"] == "100"
            assert "contact-submit" not in page.ids
            assert "phone-error" in page.ids and "mic-text-fallback" in page.ids
            assert page.ids.index("active-support-anchor") > page.ids.index("btn-end-call")


def test_share_metadata_and_brand_assets_are_public():
    import struct
    from urllib.parse import urlsplit

    with TestClient(create_app()) as client:
        for route, host in (("/gioi-thieu", "c4-app-t016.parrotgo.me"), ("/", "call.parrotgo.me")):
            page = PageStructure()
            page.feed(client.get(route).text)
            assert page.meta["og:title"] and page.meta["og:description"]
            assert "?" not in page.meta["og:description"]
            assert page.meta["og:url"] == f"https://{host}/"
            image_url = urlsplit(page.meta["og:image"])
            assert image_url.scheme == "https" and image_url.hostname == host
            response = client.get(image_url.path)
            assert response.status_code == 200
            assert response.headers["content-type"] == "image/png"
            assert response.content[:8] == b"\x89PNG\r\n\x1a\n"
            assert response.content[12:16] == b"IHDR"
            assert struct.unpack(">II", response.content[16:24]) == (1200, 630)
            assert page.meta["twitter:card"] == "summary_large_image"
            for path in page.links["icon"] + page.links["apple-touch-icon"]:
                assert client.get(path).status_code == 200


def test_landing_proxy_allows_metadata_assets():
    from urllib.parse import urlsplit

    page = PageStructure()
    page.feed((STATIC / "landing.html").read_text(encoding="utf-8"))
    assets = [urlsplit(page.meta["og:image"]).path]
    assets += [path.split("?")[0] for path in page.scripts]
    assets += [path.split("?")[0] for path in page.links.get("stylesheet", [])]
    assets += [urlsplit(path).path for path in page.links["icon"] + page.links["apple-touch-icon"]]
    for name in ("Caddyfile", "Caddyfile.production"):
        config = (STATIC.parents[2] / "deploy" / name).read_text(encoding="utf-8")
        allowed = next(line.split()[2:] for line in config.splitlines() if "@assets path" in line)
        assert set(assets) <= set(allowed), name


def test_landing_claims_are_labelled_and_never_overstate_the_product():
    import re
    text = (STATIC / "landing.html").read_text(encoding="utf-8")
    lowered = text.lower()
    # Simulations are labelled where they appear; the page never contacts the booking system.
    for label in ("Minh họa tương tác — không tạo đơn thật", "Giao diện dựng lại từ sản phẩm · dữ liệu mẫu", "Mã minh họa",
                  "Giao diện đại diện, dựng lại từ dashboard thật · dữ liệu mẫu"):
        assert label in text
    assert "Hiện tiếp nhận yêu cầu đặt xe; chưa tích hợp điều phối tài xế thực." in text
    assert "<form" not in lowered and "<input" not in lowered and "<button type=\"submit\"" not in lowered
    # No invented dispatch, ETA, fare, payment or performance claims.
    for claim in ("tài xế đang đến", "tài xế sẽ đến", "đã điều xe", "giá cước là", "đã thanh toán", "thanh toán thành công",
                  "phút nữa", "24/7", "sla", "độ chính xác 9", "tiết kiệm %", "khách hàng hài lòng"):
        assert claim not in lowered, claim
    # Evidence is split by verification level; numbers name their suite and revision.
    for level in ("Đã kiểm chứng trong CI", "Kiểm thử cục bộ", "Chờ nghiệm thu thực tế"):
        assert level in text
    assert "1.619" in text and "3e7f4bf" in text and "39108192545" in text and "Python 3.11.17" in text
    assert "Các chỉ số trên phản ánh kết quả kiểm thử kỹ thuật." in text
    for status in ("Sẵn sàng trong sản phẩm", "Cần nghiệm thu thực tế", "Chưa tích hợp"):
        assert status in text
    # Only real destinations: the customer app, the landing itself and in-page anchors (the repository is private).
    hrefs = re.findall(r'href="([^"]+)"', re.sub(r"<head>.*?</head>", "", text, flags=re.S))
    ids = set(re.findall(r'id="([^"]+)"', text))
    for href in hrefs:
        assert href in ("https://call.parrotgo.me", "https://c4-app-t016.parrotgo.me/", *SOURCES) or (href.startswith("#") and href[1:] in ids), href
    assert "github.com" not in lowered


SOURCES = (
    "https://www.nso.gov.vn/tin-tuc-thong-ke/2026/01/thong-cao-bao-chi-tinh-hinh-kinh-te-xa-hoi-quy-iv-va-nam-2025/",
    "https://insight.rakuten.com/2025-ride-hailing-app-landscape-in-vietnam/",
    "https://www.qualtrics.com/research/contact-center-2025/",
)


def _section(text, section_id):
    import re
    return re.search(rf'<section id="{section_id}".*?</section>', text, re.S).group(0)


def test_landing_story_order_and_market_evidence_is_cited():
    import re
    text = (STATIC / "landing.html").read_text(encoding="utf-8")
    order = ["vi-sao", "van-hanh", "cach-hoat-dong", "san-pham", "kha-nang", "tong-dai-vien", "kien-truc", "bang-chung", "trang-thai"]
    positions = [text.index(f'<section id="{name}"') for name in order]
    assert positions == sorted(positions) and text.index('class="hero"') < positions[0]
    assert "THỊ TRƯỜNG ĐANG CHUYỂN ĐỘNG" in text and "Từ bản thiết kế đến sản phẩm đã được thử nghiệm" in text
    market, pain, evidence = _section(text, "vi-sao"), _section(text, "van-hanh"), _section(text, "bang-chung")
    assert market.count('class="figure-item"') == 3
    # Count-up figures end on the exact sourced text already in the markup.
    for value, shown in (("6.18", "6,18"), ("66", "66%"), ("77", "77%")):
        assert re.search(rf'data-count="{re.escape(value)}"[^>]*>{re.escape(shown)}</span>', market), value
    for n, url in enumerate(SOURCES, 1):
        assert f'<li id="nguon-{n}"><a href="{url}" target="_blank" rel="noopener noreferrer">' in pain
        assert f'href="#nguon-{n}"' in market + pain
    for figure in ("6,18", "6.183,6", "22,2%", "66%", "77%", "7.436"):
        assert figure in market and figure not in evidence, figure      # market data never mixes with test results
    for caveat in ("không phải kết quả của ParrotGo", "không riêng taxi hay đặt xe qua ứng dụng",
                   "không đại diện cho toàn bộ dân số"):
        assert caveat in market, caveat
    assert "không đại diện cho cả nước" in pain and "không riêng ngành vận tải hay Việt Nam" in pain


def test_landing_operational_problem_publishes_no_unverified_figures():
    text = (STATIC / "landing.html").read_text(encoding="utf-8")
    pain = _section(text, "van-hanh")
    assert "Giả thuyết vận hành" in pain and "chưa được đo tại doanh nghiệp vận tải Việt Nam" in pain
    assert pain.count('class="pain"') == 3
    assert "chưa kết nối tổng đài điện thoại" in pain                  # browser channel only; no telephony
    for unverified in ("45.000", "60.000", "8–12", "8-12", "2 phút 30", "3–5%", "3-5%", "85%", "AI trial readiness",
                       "Actual operational data", "Verified operational statistics", "Market research findings"):
        assert unverified not in text, unverified
    for invented in ("roi", "doanh thu", "tỷ lệ cuộc gọi nhỡ", "chi phí nhân sự", "tiết kiệm", "giảm thời gian"):
        assert invented not in pain.lower(), invented


def test_landing_solution_and_capabilities_are_grounded_in_the_repository():
    import re
    text = (STATIC / "landing.html").read_text(encoding="utf-8")
    solution, story, proof, status = (_section(text, s) for s in ("van-hanh", "cach-hoat-dong", "bang-chung", "trang-thai"))
    assert re.search(r'lane-before.*?</ol>', solution, re.S).group(0).count("<li") == 5
    assert re.search(r'lane-after.*?</ol>', solution, re.S).group(0).count("<li") == 6
    for duty in ("Hiểu ý định, hỏi thêm, tổng hợp thông tin.", "Kiểm tra và xác nhận.",
                 "Lưu yêu cầu và cập nhật trạng thái.", "Xem xét, sửa/hủy và xử lý tiếp."):
        assert duty in solution, duty
    # Scroll story: eight steps, each with exactly one matching layer in the sticky visual.
    for n in range(1, 9):
        assert story.count(f'data-story-step="{n}"') == 1 and story.count(f'data-layer="{n}"') == 1, n
    # Proof: direct team testing is stated without invented counts or rates; metrics are labelled as technical.
    assert "ParrotGo đã được nhóm phát triển trực tiếp trải nghiệm và thử nghiệm các luồng nghiệp vụ." in proof
    direct = re.search(r'proof-statement.*?</p>', proof, re.S).group(0)
    assert not re.search(r"\d", direct)
    assert proof.count("Các chỉ số trên phản ánh kết quả kiểm thử kỹ thuật.") == 1
    details = re.search(r'<details class="tech tech-wide">.*?</details>', proof, re.S).group(0)
    assert "3e7f4bf" in details and "39108192545" in details
    cards = re.findall(r'<li class="cap">.*?</li>', details, re.S)
    assert len(cards) == 11
    root = STATIC.parents[2]
    for card in cards:
        paths = re.findall(r"<code>([^<]+)</code>", card)
        assert any(p.startswith("src/") for p in paths) and any(p.startswith("tests/") for p in paths), card
        for path in paths:
            assert (root / path).is_file(), path                       # every cited file really exists
    pilot = re.search(r'<div class="pilot">.*?</div>', status, re.S).group(0)
    assert "%" not in pilot and "đề xuất đo lường, không phải cam kết" in pilot
    assert "Kết nối tổng đài điện thoại (SIP)" in status
