import time
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import FileResponse, JSONResponse

from backend.config import STATIC_DIR, DOWNLOADS_DIR, APP_ENV, logger
from backend.database import init_db
from backend.routes.auth import router as auth_router
from backend.routes.projects import router as projects_router
from backend.routes.tasks import router as tasks_router
from backend.routes.materials import router as materials_router
from backend.routes.resources import router as resources_router
from backend.routes.expenses import router as expenses_router
from backend.routes.team import router as team_router
from backend.routes.notifications import router as notifications_router
from backend.routes.issues import router as issues_router
from backend.routes.documents import router as documents_router
from backend.routes.ai import router as ai_router
from backend.routes.evaluation import router as evaluation_router
from backend.routes.reports import router as reports_router
from backend.routes.vision import router as vision_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    logger.info("Structuraa API started cleanly.")
    yield


app = FastAPI(
    title="Structuraa — Enterprise Construction Management Platform",
    description="Production construction management SaaS with EVM analytics, CPM scheduling, Random Forest delay-risk prediction, and dependency-aware what-if simulation.",
    version="2.0.0",
    lifespan=lifespan,
)


# CORS
allowed_origins = ["*"] if APP_ENV != "production" else ["http://127.0.0.1:8000", "http://localhost:8000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# Global Error Boundary
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    logger.exception(f"Unhandled error on {request.method} {request.url.path}: {exc}")
    return JSONResponse(
        status_code=500,
        content={"detail": "An internal server error occurred. Please try again or contact support."},
    )


# Request logging + Cache-Control for static assets
@app.middleware("http")
async def request_middleware(request: Request, call_next):
    start = time.time()
    response = await call_next(request)
    elapsed_ms = round((time.time() - start) * 1000, 1)
    if request.url.path.startswith("/api/"):
        logger.info(f"{request.method} {request.url.path} -> {response.status_code} ({elapsed_ms}ms)")
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    return response


# Include Routers
app.include_router(auth_router)
app.include_router(projects_router)
app.include_router(tasks_router)
app.include_router(materials_router)
app.include_router(resources_router)
app.include_router(expenses_router)
app.include_router(team_router)
app.include_router(notifications_router)
app.include_router(issues_router)
app.include_router(documents_router)
app.include_router(ai_router)
app.include_router(evaluation_router)
app.include_router(reports_router)
app.include_router(vision_router)


@app.get("/api/health")
def healthcheck():
    return {
        "status": "healthy",
        "app": "Structuraa",
        "version": "2.0.0",
        "env": APP_ENV,
        "database": "SQLite (connected)",
    }


@app.get("/api/downloads/windows")
def download_windows_desktop_app():
    exe_path = DOWNLOADS_DIR / "Structuraa-Windows-x64.exe"
    if not exe_path.exists():
        return JSONResponse(
            status_code=404,
            content={"detail": "Windows desktop installer is being built or not yet available."},
        )
    return FileResponse(
        path=exe_path,
        media_type="application/octet-stream",
        filename="Structuraa-Windows-x64.exe",
    )


@app.get("/api/downloads/presentation")
def download_presentation():
    ppt_path = DOWNLOADS_DIR / "STRUCTURAA_Presentation.pptx"
    if not ppt_path.exists():
        return JSONResponse(status_code=404, content={"detail": "Presentation file not found."})
    return FileResponse(
        path=ppt_path,
        media_type="application/vnd.openxmlformats-officedocument.presentationml.presentation",
        filename="STRUCTURAA_Presentation.pptx",
    )


if STATIC_DIR.exists():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    @app.get("/")
    def serve_frontend():
        index_file = STATIC_DIR / "index.html"
        if index_file.exists():
            return FileResponse(
                index_file,
                headers={
                    "Cache-Control": "no-cache, no-store, must-revalidate",
                    "Pragma": "no-cache",
                    "Expires": "0",
                },
            )
        return {"message": "Structura API is running. Access Swagger at /docs"}
