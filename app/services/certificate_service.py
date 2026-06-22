from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Dict, Optional
from uuid import UUID
from datetime import date, datetime

from app.core.database import AsyncSessionLocal
from app.models.models import (
    Project,
    ServiceCertificate,
    WorkHour,
    User,
    Notification,
)
from app.utils.certificate_generator import (
    generate_certificate_no,
    generate_verify_token,
    generate_qr_code,
    generate_certificate_pdf,
)

ACTIVE_PROJECT_STATUSES = ["draft", "recruiting", "ongoing"]


async def issue_certificates_for_project(
    db: AsyncSession,
    project_id: UUID,
) -> List[ServiceCertificate]:
    project = await db.get(Project, project_id)
    if not project:
        raise ValueError("项目不存在")
    if project.status == "completed":
        return []

    project.status = "completed"

    existing_certs_result = await db.execute(
        select(ServiceCertificate.volunteer_id).where(
            ServiceCertificate.project_id == project_id
        )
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
    issued_date = date.today()

    for volunteer_id, total_hours in hours_list:
        total_hours = float(total_hours)
        if total_hours <= 0:
            continue
        if volunteer_id in existing_volunteer_ids:
            continue

        volunteer_result = await db.execute(
            select(User).where(User.id == volunteer_id)
        )
        volunteer = volunteer_result.scalar_one_or_none()
        if not volunteer:
            continue

        certificate_no = generate_certificate_no()
        verify_token = generate_verify_token()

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

        notif = Notification(
            user_id=volunteer_id,
            type="certificate_issued",
            title="志愿服务证书已颁发",
            content=f"您参与的「{project.title}」志愿服务证书已生成，可前往证书中心下载",
            related_id=cert.id,
        )
        db.add(notif)

        generated_certificates.append(cert)

    await db.commit()

    for cert in generated_certificates:
        await db.refresh(cert)

    return generated_certificates


async def auto_finish_expired_projects() -> Dict:
    result_info = {
        "scanned": 0,
        "completed": 0,
        "certificates_issued": 0,
        "errors": [],
    }

    try:
        async with AsyncSessionLocal() as scan_db:
            today = date.today()
            scan_result = await scan_db.execute(
                select(Project).where(
                    Project.end_date < today,
                    Project.status.in_(ACTIVE_PROJECT_STATUSES),
                )
            )
            expired_projects = scan_result.scalars().all()
            expired_project_ids = [p.id for p in expired_projects]
            expired_project_info = [
                {"id": str(p.id), "title": p.title, "status": p.status}
                for p in expired_projects
            ]

        result_info["scanned"] = len(expired_project_ids)

        if not expired_project_ids:
            print(f"[自动颁证] 无需处理，当前无过期项目")
            return result_info

        print(
            f"[自动颁证] 发现 {len(expired_project_ids)} 个过期项目: {expired_project_info}"
        )

        for project_id in expired_project_ids:
            try:
                async with AsyncSessionLocal() as project_db:
                    certs = await issue_certificates_for_project(project_db, project_id)
                    result_info["completed"] += 1
                    result_info["certificates_issued"] += len(certs)
                    print(
                        f"[自动颁证] 项目 {project_id} 已完结，生成 {len(certs)} 份证书"
                    )
            except Exception as e:
                error_msg = f"项目 {project_id} 处理失败: {e}"
                result_info["errors"].append(error_msg)
                print(f"[自动颁证] {error_msg}")
                continue

    except Exception as e:
        error_msg = f"扫描任务执行失败: {e}"
        result_info["errors"].append(error_msg)
        print(f"[自动颁证] {error_msg}")

    return result_info
