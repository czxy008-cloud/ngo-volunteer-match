import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.core.config import settings
from app.api.auth import router as auth_router
from app.api.volunteers import router as volunteers_router
from app.api.skills import router as skills_router
from app.api.projects import router as projects_router
from app.api.work_hours import router as work_hours_router
from app.api.certificates import router as certificates_router

app = FastAPI(
    title=settings.APP_NAME,
    description="非营利组织志愿者工时认证与技能匹配平台 API",
    version="1.0.0",
    debug=settings.DEBUG,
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
