"""FastAPI composition root, preserving the public HTTP interface."""

from pathlib import Path

from src.env_files import load_project_dotenv

# Preserve the entrypoint's environment loading before composing providers/routes.
load_project_dotenv()

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from src.testing.api import router as testing_router
from src.web.routes import health, livekit, pages, sessions, tts
from src.web.routes import dashboard
from src.web.routes import customer_auth, admin
from src.config import settings
from src.web.runtime import WebRuntime, lifespan


async def add_no_cache_header(request: Request, call_next):
    if settings.APP_ENV == 'production' and (request.url.path.startswith(('/api/testing', '/testing', '/api/dashboard/demo', '/dashboard-demo', '/api/auth/demo', '/docs', '/redoc', '/openapi.json', '/static/dashboard_customer_demo.html', '/static/testing.html'))):
        from fastapi.responses import Response
        return Response(status_code=404)
    response = await call_next(request)
    if request.url.path.startswith(("/static/", "/api/auth/", "/api/dashboard/", "/api/customer/", "/api/customer-auth/")) or request.url.path in ("/", "/dashboard"):
        response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
        response.headers["Pragma"] = "no-cache"
        response.headers["Expires"] = "0"
    return response


def create_app(runtime: WebRuntime | None = None) -> FastAPI:
    app = FastAPI(
        title="ParrotGo Assistant Web Interface",
        description="Interactive web interface for testing ParrotGo LLM booking agent with Voice and Text.",
        version="1.0.0",
        lifespan=lifespan,
    )
    app.state.runtime = WebRuntime() if runtime is None else runtime
    app.include_router(testing_router)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=[settings.DASHBOARD_ORIGIN, settings.CUSTOMER_ORIGIN] if settings.DASHBOARD_ENABLED else ["*"],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.middleware("http")(add_no_cache_header)
    for module in (health, livekit, sessions, tts):
        app.include_router(module.router)
    if app.state.runtime.dashboard is not None:
        app.include_router(dashboard.router)
        app.include_router(customer_auth.router)
        app.include_router(admin.router)
    static_dir = Path(__file__).parent / "static"
    if static_dir.exists():
        app.mount("/static", StaticFiles(directory=str(static_dir)), name="static")
    app.include_router(pages.router)
    return app
