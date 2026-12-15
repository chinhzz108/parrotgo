"""Private single-process RAG ASGI service."""
import asyncio
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from src.config import settings
from src.services.rag_runtime import RagRuntime


class SearchRequest(BaseModel):
    query: str
    vehicle_type: str | None = None
    high_threshold: float = Field(default=.82, ge=0, le=1)
    low_threshold: float = Field(default=.65, ge=0, le=1)
    strict_vehicle: bool = False


def create_app(runtime=None):
    runtime = runtime or RagRuntime()

    @asynccontextmanager
    async def lifespan(app):
        await asyncio.to_thread(runtime.start)
        async def watch():
            while True:
                await asyncio.sleep(settings.RAG_RELOAD_INTERVAL_SECONDS)
                await asyncio.to_thread(runtime.poll)
        task = asyncio.create_task(watch())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)
            # Wait for any in-flight build before process shutdown.
            await asyncio.to_thread(lambda: runtime.build_lock.acquire())
            runtime.build_lock.release()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.state.rag = runtime

    @app.get('/ready')
    def ready():
        status = runtime.status()
        return JSONResponse(status, status_code=200 if status['ready'] else 503)

    @app.post('/search')
    def search(request: SearchRequest):
        if not settings.RAG_ENABLED:
            from src.db.chroma_client import FALLBACK_EMPTY_KB
            return FALLBACK_EMPTY_KB
        if not runtime.status()['ready']:
            raise HTTPException(503, 'RAG not ready')
        return runtime.search(**request.model_dump())

    return app


app = create_app()
