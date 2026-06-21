import os
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.encoders import jsonable_encoder

from app.core.config import settings
from app.core.scheduler import start_scheduler, stop_scheduler
from app.api.auth import router as auth_router
from app.api.volunteers import router as volunteers_router
from app.api.skills import router as skills_router
from app.api.projects import router as projects_router
from app.api.work_hours import router as work_hours_router
from app.api.certificates import router as certificates_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title=settings.APP_NAME,
    description="非营利组织志愿者工时认证与技能匹配平台 API",
    version="1.0.0",
    debug=settings.DEBUG,
    lifespan=lifespan,
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    errors = []
    for err in exc.errors():
        loc = " -> ".join(str(x) for x in err["loc"])
        errors.append(f"[{loc}] {err['msg']}")
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
        content=jsonable_encoder({
            "detail": "请求参数验证失败",
            "errors": errors,
            "raw": exc.errors(),
        }),
    )

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)
os.makedirs(settings.CERTIFICATE_DIR, exist_ok=True)
app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")
app.mount("/certificates", StaticFiles(directory=settings.CERTIFICATE_DIR), name="certificates")


@app.get("/", tags=["系统"])
async def root():
    return {
        "name": settings.APP_NAME,
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs",
        "redoc": "/redoc",
    }


@app.get("/api/health", tags=["系统"])
async def health_check():
    return {"status": "healthy"}


app.include_router(auth_router)
app.include_router(volunteers_router)
app.include_router(skills_router)
app.include_router(projects_router)
app.include_router(work_hours_router)
app.include_router(certificates_router)
