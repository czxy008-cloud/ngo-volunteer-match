from pydantic import BaseModel, EmailStr, Field, ConfigDict
from datetime import datetime, date, time
from typing import Optional, List
from uuid import UUID


class Token(BaseModel):
    access_token: str
    token_type: str = "bearer"


class TokenData(BaseModel):
    user_id: Optional[str] = None


class UserLogin(BaseModel):
    username: str
    password: str


class UserCreate(BaseModel):
    username: str = Field(..., min_length=3, max_length=50)
    email: EmailStr
    phone: Optional[str] = None
    password: str = Field(..., min_length=6, max_length=128)
    full_name: str = Field(..., min_length=2, max_length=100)
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    role: str = "volunteer"


class UserUpdate(BaseModel):
    email: Optional[EmailStr] = None
    phone: Optional[str] = None
    full_name: Optional[str] = None
    gender: Optional[str] = None
    birth_date: Optional[date] = None
    avatar_url: Optional[str] = None


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    email: str
    phone: Optional[str]
    full_name: str
    gender: Optional[str]
    birth_date: Optional[date]
    avatar_url: Optional[str]
    role: str
    status: str
    created_at: datetime


class SkillBase(BaseModel):
    name: str
    category: Optional[str] = None
    description: Optional[str] = None
    icon: Optional[str] = None


class SkillCreate(SkillBase):
    pass


class SkillResponse(SkillBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    is_active: bool
    created_at: datetime


class VolunteerProfileBase(BaseModel):
    id_card_no: Optional[str] = None
    address: Optional[str] = None
    emergency_contact: Optional[str] = None
    emergency_phone: Optional[str] = None
    bio: Optional[str] = None
    service_preferences: Optional[str] = None
    available_times: Optional[str] = None


class VolunteerProfileCreate(VolunteerProfileBase):
    pass


class VolunteerProfileUpdate(VolunteerProfileBase):
    is_verified: Optional[bool] = None


class VolunteerProfileResponse(VolunteerProfileBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    total_hours: float
    rating: float
    is_verified: bool
    created_at: datetime
    updated_at: datetime


class VolunteerSkillBase(BaseModel):
    skill_id: UUID
    proficiency: str = "intermediate"
    cert_number: Optional[str] = None
    years_of_exp: Optional[int] = 0


class VolunteerSkillCreate(VolunteerSkillBase):
    pass


class VolunteerSkillUpdate(BaseModel):
    proficiency: Optional[str] = None
    cert_number: Optional[str] = None
    years_of_exp: Optional[int] = None


class VolunteerSkillResponse(VolunteerSkillBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    volunteer_id: UUID
    created_at: datetime
    skill: Optional[SkillResponse] = None


class UserCertificateBase(BaseModel):
    cert_name: str
    skill_id: Optional[UUID] = None
    cert_type: Optional[str] = None
    issuer: Optional[str] = None
    issue_date: Optional[date] = None
    expiry_date: Optional[date] = None


class UserCertificateCreate(UserCertificateBase):
    image_url: str


class UserCertificateUpdate(BaseModel):
    verify_status: Optional[str] = None
    verify_remark: Optional[str] = None


class UserCertificateResponse(UserCertificateBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    image_url: str
    verify_status: str
    verify_remark: Optional[str]
    verified_at: Optional[datetime]
    created_at: datetime


class ProjectBase(BaseModel):
    title: str
    description: str
    cover_image: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    start_date: date
    end_date: date
    start_time: time
    end_time: time
    max_volunteers: int = 10
    requirements: Optional[str] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None


class ProjectCreate(ProjectBase):
    skill_requirements: Optional[List[dict]] = None


class ProjectUpdate(BaseModel):
    title: Optional[str] = None
    description: Optional[str] = None
    cover_image: Optional[str] = None
    category: Optional[str] = None
    location: Optional[str] = None
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    start_time: Optional[time] = None
    end_time: Optional[time] = None
    max_volunteers: Optional[int] = None
    requirements: Optional[str] = None
    contact_name: Optional[str] = None
    contact_phone: Optional[str] = None
    status: Optional[str] = None


class ProjectResponse(ProjectBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    current_volunteers: int
    status: str
    created_by: UUID
    created_at: datetime
    updated_at: datetime


class RegistrationBase(BaseModel):
    project_id: UUID
    apply_remark: Optional[str] = None


class RegistrationCreate(RegistrationBase):
    pass


class RegistrationUpdate(BaseModel):
    register_status: str
    review_remark: Optional[str] = None


class RegistrationResponse(RegistrationBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    volunteer_id: UUID
    register_status: str
    review_remark: Optional[str]
    reviewed_at: Optional[datetime]
    created_at: datetime
    volunteer: Optional[UserResponse] = None
    project: Optional[ProjectResponse] = None


class WorkHourBase(BaseModel):
    project_id: UUID
    registration_id: UUID
    service_date: date
    declared_hours: float
    clock_in_time: Optional[datetime] = None
    clock_out_time: Optional[datetime] = None
    work_content: Optional[str] = None


class WorkHourCreate(WorkHourBase):
    pass


class WorkHourUpdate(BaseModel):
    actual_hours: Optional[float] = None
    verify_status: Optional[str] = None
    verify_remark: Optional[str] = None


class WorkHourResponse(WorkHourBase):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    volunteer_id: UUID
    actual_hours: Optional[float]
    verify_status: str
    verify_remark: Optional[str]
    verified_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime


class ServiceCertificateResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    certificate_no: str
    volunteer_id: UUID
    project_id: UUID
    total_hours: float
    issued_date: date
    qr_code_url: Optional[str]
    certificate_url: str
    verify_token: str
    is_issued: bool
    created_at: datetime


class NotificationResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    user_id: UUID
    type: str
    title: str
    content: Optional[str]
    related_id: Optional[UUID]
    is_read: bool
    created_at: datetime


class NotificationReadUpdate(BaseModel):
    is_read: bool = True


class ProjectSkillRequirementResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    project_id: UUID
    skill_id: UUID
    min_level: str
    required_count: int
    skill: Optional[SkillResponse] = None


class VerifyCertificateRequest(BaseModel):
    verify_token: str


class VerifyCertificateResponse(BaseModel):
    valid: bool
    volunteer_name: Optional[str] = None
    project_title: Optional[str] = None
    total_hours: Optional[float] = None
    issued_date: Optional[date] = None
    message: str
