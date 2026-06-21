from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from app.core.database import get_db, AsyncSessionLocal
from app.core.dependencies import get_current_user, require_roles
from app.models.models import (
    User,
    Project,
    ProjectSkillRequirement,
    Skill,
    Registration,
    VolunteerSkill,
    Notification,
    ServiceCertificate,
    WorkHour,
)
from app.schemas.schemas import (
    ProjectCreate,
    ProjectUpdate,
    ProjectResponse,
    RegistrationCreate,
    RegistrationUpdate,
    RegistrationResponse,
    ProjectSkillRequirementResponse,
    NotificationResponse,
    ServiceCertificateResponse,
)
from app.utils.file_handler import save_upload_file
from app.utils.certificate_generator import (
    generate_certificate_no,
    generate_verify_token,
    generate_qr_code,
    generate_certificate_pdf,
)
from sqlalchemy import func
from datetime import date

router = APIRouter(prefix="/api/projects", tags=["项目管理"])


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
    await db.flush()


@router.post("", response_model=ProjectResponse, status_code=201)
async def create_project(
    project_data: ProjectCreate,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    new_project = Project(
        **project_data.model_dump(exclude={"skill_requirements"}),
        created_by=current_user.id,
    )
    db.add(new_project)
    await db.flush()

    if project_data.skill_requirements:
        for req in project_data.skill_requirements:
            psr = ProjectSkillRequirement(
                project_id=new_project.id,
                skill_id=UUID(req["skill_id"]),
                min_level=req.get("min_level", "beginner"),
                required_count=req.get("required_count", 1),
            )
            db.add(psr)

    await db.commit()
    await db.refresh(new_project)

    if new_project.status == "recruiting":
        background_tasks.add_task(match_volunteers_for_project, new_project.id)

    return new_project


@router.post("/{project_id}/cover", response_model=ProjectResponse)
async def upload_project_cover(
    project_id: UUID,
    file: UploadFile = File(...),
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    file_path = await save_upload_file(file, sub_dir="projects")
    project.cover_image = file_path
    await db.commit()
    await db.refresh(project)
    return project


@router.get("", response_model=List[ProjectResponse])
async def list_projects(
    status: Optional[str] = None,
    category: Optional[str] = None,
    db: AsyncSession = Depends(get_db),
):
    query = select(Project)
    if status:
        query = query.where(Project.status == status)
    if category:
        query = query.where(Project.category == category)
    result = await db.execute(query.order_by(Project.created_at.desc()))
    return result.scalars().all()


@router.get("/my-projects", response_model=List[ProjectResponse])
async def list_my_registered_projects(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(Project)
        .join(Registration, Registration.project_id == Project.id)
        .where(Registration.volunteer_id == current_user.id)
        .order_by(Project.created_at.desc())
    )
    return result.scalars().all()


@router.get("/my-registrations", response_model=List[RegistrationResponse])
async def list_my_registrations(
    status: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Registration).where(Registration.volunteer_id == current_user.id)
    if status:
        query = query.where(Registration.register_status == status)
    result = await db.execute(query.order_by(Registration.created_at.desc()))
    return result.scalars().all()


@router.get("/notifications", response_model=List[NotificationResponse])
async def list_my_notifications(
    is_read: Optional[str] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(Notification).where(Notification.user_id == current_user.id)
    if is_read is not None:
        is_read_val = str(is_read).lower() in ("true", "1", "yes", "y")
        query = query.where(Notification.is_read == is_read_val)
    result = await db.execute(query.order_by(Notification.created_at.desc()))
    return result.scalars().all()


@router.get("/{project_id}", response_model=ProjectResponse)
async def get_project_detail(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    return project


@router.put("/{project_id}", response_model=ProjectResponse)
async def update_project(
    project_id: UUID,
    project_data: ProjectUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    update_data = project_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(project, key, value)

    await db.commit()
    await db.refresh(project)
    return project


@router.post("/{project_id}/finish", response_model=List[ServiceCertificateResponse])
async def finish_project_and_issue_certificates(
    project_id: UUID,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.status == "completed":
        raise HTTPException(status_code=400, detail="项目已完结，证书已颁发")

    project.status = "completed"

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
    issued_date = date.today()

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


@router.get("/{project_id}/skills", response_model=List[ProjectSkillRequirementResponse])
async def get_project_skill_requirements(
    project_id: UUID,
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(ProjectSkillRequirement)
        .where(ProjectSkillRequirement.project_id == project_id)
    )
    return result.scalars().all()


@router.post("/{project_id}/register", response_model=RegistrationResponse, status_code=201)
async def register_for_project(
    project_id: UUID,
    reg_data: Optional[RegistrationCreate] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")
    if project.status != "recruiting":
        raise HTTPException(status_code=400, detail="项目当前不接受报名")
    if project.current_volunteers >= project.max_volunteers:
        raise HTTPException(status_code=400, detail="项目报名人数已满")

    result = await db.execute(
        select(Registration).where(
            Registration.project_id == project_id,
            Registration.volunteer_id == current_user.id,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="已报名过该项目")

    apply_remark = reg_data.apply_remark if reg_data else None
    registration = Registration(
        project_id=project_id,
        volunteer_id=current_user.id,
        apply_remark=apply_remark,
    )
    db.add(registration)
    await db.commit()
    await db.refresh(registration)
    return registration


@router.get("/{project_id}/registrations", response_model=List[RegistrationResponse])
async def list_project_registrations(
    project_id: UUID,
    status: Optional[str] = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(Registration).where(Registration.project_id == project_id)
    if status:
        query = query.where(Registration.register_status == status)
    result = await db.execute(query.order_by(Registration.created_at.desc()))
    return result.scalars().all()


@router.put("/registrations/{reg_id}", response_model=RegistrationResponse)
async def review_registration(
    reg_id: UUID,
    review_data: RegistrationUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    registration = await db.get(Registration, reg_id)
    if not registration:
        raise HTTPException(status_code=404, detail="报名记录不存在")

    registration.register_status = review_data.register_status
    registration.review_remark = review_data.review_remark
    registration.reviewed_by = current_user.id
    registration.reviewed_at = datetime.utcnow()

    if review_data.register_status == "approved":
        project = await db.get(Project, registration.project_id)
        if project:
            project.current_volunteers += 1

        await send_notification(
            db,
            registration.volunteer_id,
            "registration_approved",
            "报名审核通过",
            f"您报名的项目已审核通过",
            registration.project_id,
        )
    elif review_data.register_status == "rejected":
        await send_notification(
            db,
            registration.volunteer_id,
            "registration_rejected",
            "报名审核未通过",
            review_data.review_remark or "很遗憾您的报名未通过审核",
            registration.project_id,
        )

    await db.commit()
    await db.refresh(registration)
    return registration


@router.post("/{project_id}/match-volunteers")
async def trigger_match_volunteers(
    project_id: UUID,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    project = await db.get(Project, project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    background_tasks.add_task(match_volunteers_for_project, project_id)
    return {"message": "智能匹配任务已启动，将向符合条件的志愿者推送通知"}


async def match_volunteers_for_project(project_id: UUID):
    async with AsyncSessionLocal() as db:
        try:
            project = await db.get(Project, project_id)
            if not project:
                return

            skill_req_result = await db.execute(
                select(ProjectSkillRequirement).where(ProjectSkillRequirement.project_id == project_id)
            )
            skill_requirements = skill_req_result.scalars().all()

            if not skill_requirements:
                return

            required_skill_ids = [req.skill_id for req in skill_requirements]

            matched_volunteers_result = await db.execute(
                select(VolunteerSkill.volunteer_id)
                .where(VolunteerSkill.skill_id.in_(required_skill_ids))
                .distinct()
            )
            matched_volunteer_ids = [row[0] for row in matched_volunteers_result.all()]

            registered_result = await db.execute(
                select(Registration.volunteer_id).where(Registration.project_id == project_id)
            )
            registered_ids = [row[0] for row in registered_result.all()]

            notif_result = await db.execute(
                select(Notification.user_id).where(
                    Notification.related_id == project_id,
                    Notification.type == "project_match",
                )
            )
            notified_ids = [row[0] for row in notif_result.all()]

            for vid in matched_volunteer_ids:
                if vid in registered_ids or vid in notified_ids:
                    continue
                notif = Notification(
                    user_id=vid,
                    type="project_match",
                    title="新活动推荐：您的技能与项目匹配",
                    content=f"项目「{project.title}」正在招募志愿者，您的技能符合要求，快去报名吧！",
                    related_id=project_id,
                )
                db.add(notif)

            await db.commit()
        except Exception as e:
            print(f"[match_volunteers] error: {e}")
            await db.rollback()


@router.put("/notifications/{notif_id}")
async def mark_notification_read(
    notif_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    notification = await db.get(Notification, notif_id)
    if not notification:
        raise HTTPException(status_code=404, detail="通知不存在")
    if notification.user_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限操作")

    notification.is_read = True
    await db.commit()
    return {"message": "已标记为已读"}
