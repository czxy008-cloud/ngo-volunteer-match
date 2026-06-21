from fastapi import APIRouter, Depends, HTTPException, UploadFile, File
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Optional
from uuid import UUID
from datetime import datetime

from app.core.database import get_db
from app.core.dependencies import get_current_user, require_roles
from app.models.models import User, VolunteerSkill, Skill, UserCertificate, Notification
from app.schemas.schemas import (
    SkillResponse,
    VolunteerSkillCreate,
    VolunteerSkillResponse,
    VolunteerSkillUpdate,
    UserCertificateCreate,
    UserCertificateResponse,
    UserCertificateUpdate,
)
from app.utils.file_handler import save_upload_file

router = APIRouter(prefix="/api/skills", tags=["技能管理"])


@router.get("", response_model=List[SkillResponse])
async def list_skills(db: AsyncSession = Depends(get_db)):
    result = await db.execute(select(Skill).where(Skill.is_active == True).order_by(Skill.category, Skill.name))
    return result.scalars().all()


@router.post("/my-skills", response_model=VolunteerSkillResponse, status_code=201)
async def add_my_skill(
    skill_data: VolunteerSkillCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    skill = await db.get(Skill, skill_data.skill_id)
    if not skill:
        raise HTTPException(status_code=404, detail="技能不存在")

    result = await db.execute(
        select(VolunteerSkill).where(
            VolunteerSkill.volunteer_id == current_user.id,
            VolunteerSkill.skill_id == skill_data.skill_id,
        )
    )
    if result.scalar_one_or_none():
        raise HTTPException(status_code=400, detail="已添加过该技能")

    vs = VolunteerSkill(
        volunteer_id=current_user.id,
        skill_id=skill_data.skill_id,
        proficiency=skill_data.proficiency,
        cert_number=skill_data.cert_number,
        years_of_exp=skill_data.years_of_exp,
    )
    db.add(vs)
    await db.commit()
    await db.refresh(vs)
    return vs


@router.get("/my-skills", response_model=List[VolunteerSkillResponse])
async def list_my_skills(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(VolunteerSkill)
        .where(VolunteerSkill.volunteer_id == current_user.id)
        .order_by(VolunteerSkill.created_at.desc())
    )
    return result.scalars().all()


@router.put("/my-skills/{vs_id}", response_model=VolunteerSkillResponse)
async def update_my_skill(
    vs_id: UUID,
    skill_data: VolunteerSkillUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    vs = await db.get(VolunteerSkill, vs_id)
    if not vs:
        raise HTTPException(status_code=404, detail="技能记录不存在")
    if vs.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限修改")

    update_data = skill_data.model_dump(exclude_unset=True)
    for key, value in update_data.items():
        setattr(vs, key, value)

    await db.commit()
    await db.refresh(vs)
    return vs


@router.delete("/my-skills/{vs_id}", status_code=204)
async def delete_my_skill(
    vs_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    vs = await db.get(VolunteerSkill, vs_id)
    if not vs:
        raise HTTPException(status_code=404, detail="技能记录不存在")
    if vs.volunteer_id != current_user.id:
        raise HTTPException(status_code=403, detail="无权限删除")

    await db.delete(vs)
    await db.commit()
    return None


@router.post("/certificates/upload", response_model=UserCertificateResponse, status_code=201)
async def upload_certificate_image(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    file_path = await save_upload_file(file, sub_dir="certificates")
    cert = UserCertificate(
        user_id=current_user.id,
        cert_name=file.filename,
        image_url=file_path,
    )
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    return cert


@router.post("/certificates", response_model=UserCertificateResponse, status_code=201)
async def create_certificate_record(
    cert_data: UserCertificateCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    cert = UserCertificate(
        user_id=current_user.id,
        **cert_data.model_dump(),
    )
    db.add(cert)
    await db.commit()
    await db.refresh(cert)
    return cert


@router.get("/certificates", response_model=List[UserCertificateResponse])
async def list_my_certificates(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    result = await db.execute(
        select(UserCertificate)
        .where(UserCertificate.user_id == current_user.id)
        .order_by(UserCertificate.created_at.desc())
    )
    return result.scalars().all()


@router.get("/admin/certificates", response_model=List[UserCertificateResponse])
async def list_all_certificates_admin(
    verify_status: Optional[str] = None,
    user_id: Optional[UUID] = None,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    query = select(UserCertificate)
    if verify_status:
        query = query.where(UserCertificate.verify_status == verify_status)
    if user_id:
        query = query.where(UserCertificate.user_id == user_id)
    result = await db.execute(query.order_by(UserCertificate.created_at.desc()))
    return result.scalars().all()


@router.put("/admin/certificates/{cert_id}", response_model=UserCertificateResponse)
async def review_certificate_admin(
    cert_id: UUID,
    review_data: UserCertificateUpdate,
    current_user: User = Depends(require_roles("admin")),
    db: AsyncSession = Depends(get_db),
):
    cert = await db.get(UserCertificate, cert_id)
    if not cert:
        raise HTTPException(status_code=404, detail="资质证明不存在")

    if review_data.verify_status:
        cert.verify_status = review_data.verify_status
    if review_data.verify_remark:
        cert.verify_remark = review_data.verify_remark

    cert.verified_by = current_user.id
    cert.verified_at = datetime.utcnow()

    notif_title = "资质证明审核通过" if cert.verify_status == "approved" else "资质证明审核未通过"
    notif_content = cert.verify_remark or (
        "您提交的资质证明已通过审核" if cert.verify_status == "approved" else "您提交的资质证明未通过审核"
    )
    notif = Notification(
        user_id=cert.user_id,
        type="system",
        title=notif_title,
        content=notif_content,
        related_id=cert.id,
    )
    db.add(notif)

    await db.commit()
    await db.refresh(cert)
    return cert
