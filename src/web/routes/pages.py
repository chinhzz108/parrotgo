"""Pages HTTP routes."""

from pathlib import Path

from fastapi import APIRouter
from fastapi.responses import FileResponse, HTMLResponse

router = APIRouter()

static_dir = Path(__file__).resolve().parents[1] / "static"


@router.get("/gioi-thieu", include_in_schema=False)
async def serve_landing():
    """Public introduction; no customer session or voice initialization."""
    from src.config import settings
    if settings.SERVICE_AREA_MODE != "pilot":
        return FileResponse(
            static_dir / "landing.html", headers={"Cache-Control": "no-cache"}
        )
    # PR-08E: a pilot never advertises nationwide booking.
    from src.services.service_area import service_label
    html = _pilot_scope((static_dir / "landing.html").read_text(encoding="utf-8")).replace(
        NATIONWIDE_CLAIM, f"ParrotGo hiện hỗ trợ đặt xe trong khu vực {service_label()}. "
                          "Chúng tôi sẽ từng bước mở rộng sang các tỉnh, thành khác.")
    return HTMLResponse(html, headers={"Cache-Control": "no-cache"})


NATIONWIDE_CLAIM = "Tổng đài hỗ trợ toàn quốc Việt Nam. Hệ thống sẽ kiểm tra địa chỉ khi bạn trao đổi."
NATIONWIDE_BADGE = "Hỗ trợ toàn quốc Việt Nam"


def _pilot_scope(html: str) -> str:
    """PR-08K.1: short scope badges (landing benefit strip, customer welcome note) name the pilot area."""
    from src.services.service_area import service_label
    return html.replace(NATIONWIDE_BADGE, f"Đặt xe trong khu vực {service_label()}")


@router.get("/testing")
async def serve_testing():
    return FileResponse(
        static_dir / "testing.html", headers={"Cache-Control": "no-store"}
    )


@router.get("/")
async def serve_index():
    """Serve main web UI index."""
    index_file = static_dir / "index.html"
    from src.config import settings
    if index_file.exists() and settings.SERVICE_AREA_MODE == "pilot":
        return HTMLResponse(_pilot_scope(index_file.read_text(encoding="utf-8")),
                            headers={"Cache-Control": "no-cache, no-store, must-revalidate"})
    if index_file.exists():
        return FileResponse(
            str(index_file),
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )
    return {"message": "ParrotGo Web UI frontend not built yet"}
