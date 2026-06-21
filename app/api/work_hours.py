from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from typing import List, Optional
from uuid import UUID
from datetime import datetime, date

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.models import (
    User,
    WorkHour,
    Registration,
    Project,
    VolunteerProfile,
    Notification,
)
from app.schemas.schemas import (
    WorkHourCreate,
    WorkHourUpdate,
    WorkHourResponse,
)

router = APIRouter(prefix="/api/work-hours", tags=["工时管理"])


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


async def update_volunteer_total_hours(db: AsyncSession, volunteer_id: UUID):
    result = await db.execute(
        select(func.coalesce(func.sum(WorkHour.actual_hours), 0)).where(
            WorkHour.volunteer_id == volunteer_id,
            WorkHour.verify_status.in_(["approved", "adjusted"]),
        )
    )
    total = result.scalar() or 0

    profile_result = await db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == volunteer_id)
    )
    profile = profile_result.scalar_one_or_none()
    if profile:
        profile.total_hours = float(total)


@router.post("", response_model=WorkHourResponse, status_code=201)
async def create_work_hour(
    wh_data: WorkHourCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    registration = await db.get(Registration, wh_data.registration_id)
    if not registration:
        raise HTTPException(status_code=404, detail="报名记录不存在")
    if registration.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限操作")
    if registration.register_status != "approved":
        raise HTTPException(status_code=400, detail="报名尚未审核通过，无法记录工时")

    project = await db.get(Project, wh_data.project_id)
    if not project:
        raise HTTPException(status_code=404, detail="项目不存在")

    wh = WorkHour(
        project_id=wh_data.project_id,
        volunteer_id=current_user.id,
        registration_id=wh_data.registration_id,
        service_date=wh_data.service_date,
        declared_hours=wh_data.declared_hours,
        clock_in_time=wh_data.clock_in_time,
        clock_out_time=wh_data.clock_out_time,
        work_content=wh_data.work_content,
        verify_status="pending",
    )
    db.add(wh)
    await db.commit()
    await db.refresh(wh)
    return wh


@router.get("/my-hours", response_model=List[WorkHourResponse])
async def list_my_work_hours(
    project_id: Optional[UUID] = None,
    verify_status: Optional[str] = None,
    start_date: Optional[date] = None,
    end_date: Optional[date] = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    query = select(WorkHour).where(WorkHour.volunteer_id == current_user.id)
    if project_id:
        query = query.where(WorkHour.project_id == project_id)
    if verify_status:
        query = query.where(WorkHour.verify_status == verify_status)
    if start_date:
        query = query.where(WorkHour.service_date >= start_date)
    if end_date:
        query = query.where(WorkHour.service_date <= end_date)

    result = await db.execute(query.order_by(WorkHour.service_date.desc()))
    return result.scalars().all()


@router.get("/project/{project_id}", response_model=List[WorkHourResponse])
async def list_project_work_hours(
    project_id: UUID,
    verify_status: Optional[str] = None,
    volunteer_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(WorkHour).where(WorkHour.project_id == project_id)
    if verify_status:
        query = query.where(WorkHour.verify_status == verify_status)
    if volunteer_id:
        query = query.where(WorkHour.volunteer_id == volunteer_id)

    result = await db.execute(query.order_by(WorkHour.service_date.desc()))
    return result.scalars().all()


@router.get("/pending", response_model=List[WorkHourResponse])
async def list_pending_work_hours(
    project_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(WorkHour).where(WorkHour.verify_status == "pending")
    if project_id:
        query = query.where(WorkHour.project_id == project_id)

    result = await db.execute(query.order_by(WorkHour.created_at.asc()))
    return result.scalars().all()


@router.get("/summary/my")
async def get_my_work_hours_summary(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    total_result = await db.execute(
        select(func.coalesce(func.sum(WorkHour.actual_hours), 0)).where(
            WorkHour.volunteer_id == current_user.id,
            WorkHour.verify_status.in_(["approved", "adjusted"]),
        )
    )
    total_hours = float(total_result.scalar() or 0)

    pending_result = await db.execute(
        select(func.count()).where(
            WorkHour.volunteer_id == current_user.id,
            WorkHour.verify_status == "pending",
        )
    )
    pending_count = pending_result.scalar() or 0

    project_count_result = await db.execute(
        select(func.count(func.distinct(WorkHour.project_id))).where(
            WorkHour.volunteer_id == current_user.id,
            WorkHour.verify_status.in_(["approved", "adjusted"]),
        )
    )
    project_count = project_count_result.scalar() or 0

    return {
        "total_approved_hours": total_hours,
        "pending_count": pending_count,
        "participated_projects": project_count,
    }


@router.get("/{wh_id}", response_model=WorkHourResponse)
async def get_work_hour_detail(
    wh_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    wh = await db.get(WorkHour, wh_id)
    if not wh:
        raise HTTPException(status_code=404, detail="工时记录不存在")
    if current_user.role != "admin" and wh.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限查看")
    return wh


@router.put("/{wh_id}", response_model=WorkHourResponse)
async def review_work_hour(
    wh_id: UUID,
    review_data: WorkHourUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    wh = await db.get(WorkHour, wh_id)
    if not wh:
        raise HTTPException(status_code=404, detail="工时记录不存在")

    if review_data.verify_status:
        wh.verify_status = review_data.verify_status

    if review_data.actual_hours is not None:
        wh.actual_hours = review_data.actual_hours
    elif review_data.verify_status in ["approved", "adjusted"] and wh.actual_hours is None:
        wh.actual_hours = wh.declared_hours

    if review_data.verify_remark:
        wh.verify_remark = review_data.verify_remark

    wh.verified_by = current_user.id
    wh.verified_at = datetime.utcnow()

    await update_volunteer_total_hours(db, wh.volunteer_id)

    if review_data.verify_status == "approved":
        await send_notification(
            db,
            wh.volunteer_id,
            "hours_approved",
            "工时审核通过",
            f"您申报的 {wh.declared_hours} 工时已审核通过",
            wh.id,
        )
    elif review_data.verify_status == "adjusted":
        await send_notification(
            db,
            wh.volunteer_id,
            "hours_approved",
            "工时已审核(已调整)",
            f"您申报的工时已审核，核定工时：{wh.actual_hours} 小时。备注：{review_data.verify_remark or '无'}",
            wh.id,
        )
    elif review_data.verify_status == "rejected":
        await send_notification(
            db,
            wh.volunteer_id,
            "hours_rejected",
            "工时审核未通过",
            review_data.verify_remark or "很遗憾您申报的工时未通过审核",
            wh.id,
        )

    await db.commit()
    await db.refresh(wh)
    return wh
