from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List
from uuid import UUID

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.models import User, VolunteerProfile, VolunteerSkill, Skill
from app.schemas.schemas import (
    UserResponse,
    UserUpdate,
    VolunteerProfileCreate,
    VolunteerProfileUpdate,
    VolunteerProfileResponse,
    VolunteerSkillResponse,
)

router = APIRouter(prefix="/api/volunteers", tags=["志愿者管理"])


@router.get("/me", response_model=UserResponse)
async def get_my_profile(current_user: User = Depends(get_current_user)):
    return current_user


@router.put("/me", response_model=UserResponse)
async def update_my_profile(
    user_data: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    update_data = user_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(current_user, key, value)
    await db.commit()
    await db.refresh(current_user)
    return current_user


@router.get("/me/profile", response_model=VolunteerProfileResponse)
async def get_my_volunteer_profile(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="志愿者档案不存在")
    return profile


@router.put("/me/profile", response_model=VolunteerProfileResponse)
async def update_my_volunteer_profile(
    profile_data: VolunteerProfileUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == current_user.id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        profile = VolunteerProfile(user_id=current_user.id)
        db.add(profile)
        await db.flush()

    update_data = profile_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(profile, key, value)

    await db.commit()
    await db.refresh(profile)
    return profile


@router.get("", response_model=List[UserResponse])
async def list_volunteers(
    role: str = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(User)
    if role:
        query = query.where(User.role == role)
    result = await db.execute(query.order_by(User.created_at.desc()))
    return result.scalars().all()


@router.get("/{volunteer_id}", response_model=UserResponse)
async def get_volunteer_detail(
    volunteer_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    user = await db.get(User, volunteer_id)
    if not user:
        raise HTTPException(status_code=404, detail="用户不存在")
    return user


@router.get("/{volunteer_id}/profile", response_model=VolunteerProfileResponse)
async def get_volunteer_profile(
    volunteer_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(VolunteerProfile).where(VolunteerProfile.user_id == volunteer_id)
    )
    profile = result.scalar_one_or_none()
    if not profile:
        raise HTTPException(status_code=404, detail="志愿者档案不存在")
    return profile


@router.get("/{volunteer_id}/skills", response_model=List[VolunteerSkillResponse])
async def get_volunteer_skills(
    volunteer_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(VolunteerSkill)
        .where(VolunteerSkill.volunteer_id == volunteer_id)
        .order_by(VolunteerSkill.created_at.desc())
    )
    return result.scalars().all()
