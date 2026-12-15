"""Local acceptance-test endpoints, with strict IDs and bounded payloads."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from src.testing import store
from src.testing.catalog import CASES, VERSION

router = APIRouter(prefix="/api/testing")


def invoke(function, *args):
    try:
        return function(*args)
    except FileNotFoundError:
        raise HTTPException(404, "Run not found")
    except ValueError as exc:
        raise HTTPException(400, str(exc))
    except OSError:
        store.logger.exception("Cannot access acceptance evidence files")
        raise HTTPException(503, "Không truy cập được tệp bằng chứng. Kiểm tra quyền ghi và tệp run.json đang bị khóa; dữ liệu đã lưu vẫn được giữ.")


class NewRun(BaseModel):
    tester: str = Field(min_length=1, max_length=200)


class Evidence(BaseModel):
    type: str = Field(min_length=1, max_length=100)
    data: dict = Field(default_factory=dict)


class Screenshot(BaseModel):
    png: str = Field(max_length=11_184_816)


class Verdict(BaseModel):
    status: str
    actual: str = Field(min_length=1, max_length=10000)
    checks: dict[str, bool] = Field(default_factory=dict)


@router.get("/catalog")
def catalog():
    return {"version": VERSION, "cases": CASES}


@router.get("/runs")
def runs():
    return store.listing()


@router.post("/runs")
def create(payload: NewRun):
    return invoke(store.create, payload.tester, "web")


@router.get("/runs/{run_id}")
def read(run_id: str):
    return invoke(store.load, run_id)


@router.post("/runs/{run_id}/cases/{case_id}/begin")
def begin(run_id: str, case_id: str):
    return invoke(store.begin, run_id, case_id)


@router.post("/runs/{run_id}/cases/{case_id}/events")
def event(run_id: str, case_id: str, payload: Evidence):
    return invoke(store.event, run_id, case_id, payload.model_dump())


@router.post("/runs/{run_id}/cases/{case_id}/screenshots")
def screenshot(run_id: str, case_id: str, payload: Screenshot):
    return invoke(store.screenshot, run_id, case_id, payload.png)


@router.post("/runs/{run_id}/cases/{case_id}/finish")
def finish(run_id: str, case_id: str, payload: Verdict):
    return invoke(store.finish, run_id, case_id, payload.status, payload.actual, payload.checks)


@router.get("/runs/{run_id}/cases/{case_id}/database")
def database(run_id: str, case_id: str):
    return invoke(store.database_summary, run_id, case_id)


@router.get("/runs/{run_id}/bundle")
def bundle(run_id: str):
    content = invoke(store.bundle, run_id)
    return Response(content, media_type="application/zip", headers={"Content-Disposition": f'attachment; filename="parrotgo-{run_id}.zip"'})


@router.get("/runs/{run_id}/screenshot")
def saved_screenshot(run_id: str, file: str):
    data = invoke(store.load, run_id)
    allowed = {image["file"] for result in data["cases"].values() for image in result["screenshots"]}
    if file not in allowed:
        raise HTTPException(404, "Screenshot not found")
    return FileResponse(store.run_dir(run_id) / file, media_type="image/png")
