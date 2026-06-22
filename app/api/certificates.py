from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from uuid import UUID
from datetime import date
import os

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.core.config import settings
from app.models.models import (
    User,
    ServiceCertificate,
    Project,
    WorkHour,
    Notification,
)
from app.schemas.schemas import (
    ServiceCertificateResponse,
    VerifyCertificateResponse,
)
from app.utils.certificate_generator import (
    generate_certificate_no,
    generate_verify_token,
    generate_qr_code,
    generate_certificate_pdf,
)
from app.services.certificate_service import auto_finish_expired_projects

router = APIRouter(prefix="/api/certificates", tags=["证书管理"])


async def send_notification(
    db: AsyncSession,
    user_id: UUID,
    notif_type: str,
    title: str,
    content: Optional[str] = None,
    related_id: Optional[UUID] = None,
):
    notif = Notification(
        user_id=user_id,
        type=notif_type,
        title=title,
        content=content,
        related_id=related_id,
    )
    db.add(notif)


@router.post("/generate/project/{project_id}", response_model=List[ServiceCertificateResponse], status_code=201)
async def generate_certificates_for_project(
    project_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    existing_certs_result = await db.execute(
        select(ServiceCertificate.volunteer_id).where(ServiceCertificate.project_id == project_id)
    )
    existing_volunteer_ids = [row[0] for row in existing_certs_result.all()]

    hours_result = await db.execute(
        select(
            WorkHour.volunteer_id,
            func.coalesce(func.sum(WorkHour.actual_hours), 0).label("total_hours"),
        )
        .where(
            WorkHour.project_id == project_id,
            WorkHour.verify_status.in_(["approved", "adjusted"]),
        )
        .group_by(WorkHour.volunteer_id)
    )
    hours_list = hours_result.all()

    generated_certificates = []

    for volunteer_id, total_hours in hours_list:
        total_hours = float(total_hours)
        if total_hours <= 0:
            continue
        if volunteer_id in existing_volunteer_ids:
            continue

        volunteer_result = await db.execute(select(User).where(User.id == volunteer_id))
        volunteer = volunteer_result.scalar_one_or_none()
        if not volunteer:
            continue

        certificate_no = generate_certificate_no()
        verify_token = generate_verify_token()
        issued_date = date.today()

        qr_code_path = generate_qr_code(verify_token, certificate_no)
        pdf_path = generate_certificate_pdf(
            certificate_no=certificate_no,
            volunteer_name=volunteer.full_name,
            project_title=project.title,
            total_hours=total_hours,
            issued_date=issued_date,
            qr_code_path=qr_code_path,
        )

        cert = ServiceCertificate(
            certificate_no=certificate_no,
            volunteer_id=volunteer_id,
            project_id=project_id,
            total_hours=total_hours,
            issued_date=issued_date,
            qr_code_url=qr_code_path,
            certificate_url=pdf_path,
            verify_token=verify_token,
            is_issued=True,
        )
        db.add(cert)
        await db.flush()

        await send_notification(
            db,
            volunteer_id,
            "certificate_issued",
            "志愿服务证书已颁发",
            f"您参与的「{project.title}」志愿服务证书已生成，可前往证书中心下载",
            cert.id,
        )

        generated_certificates.append(cert)

    await db.commit()

    for cert in generated_certificates:
        await db.refresh(cert)

    return generated_certificates


@router.post("/generate/volunteer/{volunteer_id}/project/{project_id}", response_model=ServiceCertificateResponse, status_code=201)
async def generate_single_certificate(
    volunteer_id: UUID,
    project_id: UUID,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    volunteer = await db.get(User, volunteer_id)
    if not volunteer:
        raise HTTPException(status_code=404, detail="志愿者不存在")

    existing_result = await db.execute(
        select(ServiceCertificate).where(
            ServiceCertificate.project_id == project_id,
            ServiceCertificate.volunteer_id == volunteer_id,
        )
    )
    if existing_result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="该志愿者在本项目的证书已生成")

    hours_result = await db.execute(
        select(func.coalesce(func.sum(WorkHour.actual_hours), 0)).where(
            WorkHour.project_id == project_id,
            WorkHour.volunteer_id == volunteer_id,
            WorkHour.verify_status.in_(["approved", "adjusted"]),
        )
    )
    total_hours = float(hours_result.scalar() or 0)
    if total_hours <= 0:
        raise HTTPException(status_code=400, detail="该志愿者暂无有效工时记录")

    certificate_no = generate_certificate_no()
    verify_token = generate_verify_token()
    issued_date = date.today()

    qr_code_path = generate_qr_code(verify_token, certificate_no)
    pdf_path = generate_certificate_pdf(
        certificate_no=certificate_no,
        volunteer_name=volunteer.full_name,
        project_title=project.title,
        total_hours=total_hours,
        issued_date=issued_date,
        qr_code_path=qr_code_path,
    )

    cert = ServiceCertificate(
        certificate_no=certificate_no,
        volunteer_id=volunteer_id,
        project_id=project_id,
        total_hours=total_hours,
        issued_date=issued_date,
        qr_code_url=qr_code_path,
        certificate_url=pdf_path,
        verify_token=verify_token,
        is_issued=True,
    )
    db.add(cert)

    await send_notification(
        db,
        volunteer_id,
        "certificate_issued",
        "志愿服务证书已颁发",
        f"您参与的「{project.title}」志愿服务证书已生成，可前往证书中心下载",
        cert.id,
    )

    await db.commit()
    await db.refresh(cert)
    return cert


@router.get("/my-certificates", response_model=List[ServiceCertificateResponse])
async def list_my_certificates(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ServiceCertificate)
        .where(ServiceCertificate.volunteer_id == current_user.id)
        .order_by(ServiceCertificate.created_at.desc())
    )
    return result.scalars().all()


@router.get("", response_model=List[ServiceCertificateResponse])
async def list_all_certificates(
    project_id: Optional[UUID] = None,
    volunteer_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(ServiceCertificate)
    if project_id:
        query = query.where(ServiceCertificate.project_id == project_id)
    if volunteer_id:
        query = query.where(ServiceCertificate.volunteer_id == volunteer_id)

    result = await db.execute(query.order_by(ServiceCertificate.created_at.desc()))
    return result.scalars().all()


@router.get("/{cert_id}", response_model=ServiceCertificateResponse)
async def get_certificate_detail(
    cert_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cert = await db.get(ServiceCertificate, cert_id)
    if not cert:
        raise HTTPException(status_code=404, detail="证书不存在")
    if current_user.role != "admin" and cert.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限查看")
    return cert


@router.get("/{cert_id}/download")
async def download_certificate(
    cert_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cert = await db.get(ServiceCertificate, cert_id)
    if not cert:
        raise HTTPException(status_code=404, detail="证书不存在")
    if current_user.role != "admin" and cert.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限下载")

    if not os.path.exists(cert.certificate_url):
        raise HTTPException(status_code=404, detail="证书文件不存在")

    filename = f"{cert.certificate_no}.pdf"
    return FileResponse(
        cert.certificate_url,
        media_type="application/pdf",
        filename=filename,
    )


@router.get("/verify/public", response_model=VerifyCertificateResponse)
async def verify_certificate_public(
    token: str,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ServiceCertificate).where(ServiceCertificate.verify_token == token)
    )
    cert = result.scalar_one_or_none()

    if not cert:
        return VerifyCertificateResponse(
            valid=False,
            message="证书无效或不存在，请检查防伪Token是否正确",
        )

    volunteer = await db.get(User, cert.volunteer_id)
    project = await db.get(Project, cert.project_id)

    return VerifyCertificateResponse(
        valid=True,
        volunteer_name=volunteer.full_name if volunteer else None,
        project_title=project.title if project else None,
        total_hours=float(cert.total_hours),
        issued_date=cert.issued_date,
        message="证书验证通过，信息真实有效",
    )


@router.post("/auto-scan", tags=["系统管理"])
async def trigger_auto_certificate_scan(
    current_user: User = Depends(require_roles("admin")),
):
    result = await auto_finish_expired_projects()
    return {
        "message": f"自动颁证扫描完成：扫描 {result['scanned']} 个过期项目，完结 {result['completed']} 个，生成 {result['certificates_issued']} 份证书",
        "scanned": result["scanned"],
        "completed": result["completed"],
        "certificates_issued": result["certificates_issued"],
        "errors": result["errors"],
    }
