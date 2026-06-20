from sqlalchemy import Column, String, Boolean, ForeignKey, Date, Time, Integer, Text, DECIMAL, UUID, DateTime
from sqlalchemy.orm import relationship
from app.core.database import Base
from app.models.base import BaseModel
import uuid


class User(Base, BaseModel):
    __tablename__ = "users"

    username = Column(String(50), unique=True, nullable=False)
    email = Column(String(100), unique=True, nullable=False)
    phone = Column(String(20))
    password_hash = Column(String(255), nullable=False)
    full_name = Column(String(100), nullable=False)
    gender = Column(String(10))
    birth_date = Column(Date)
    avatar_url = Column(String(500))
    role = Column(String(20), nullable=False, default="volunteer")
    status = Column(String(20), nullable=False, default="active")

    volunteer_profile = relationship(
        "VolunteerProfile", back_populates="user", uselist=False, cascade="all, delete-orphan"
    )
    skills = relationship("VolunteerSkill", back_populates="volunteer", cascade="all, delete-orphan")
    certificates = relationship("UserCertificate", back_populates="user", cascade="all, delete-orphan", foreign_keys="UserCertificate.user_id")
    created_projects = relationship("Project", back_populates="creator", foreign_keys="Project.created_by")
    registrations = relationship("Registration", back_populates="volunteer", cascade="all, delete-orphan")
    work_hours = relationship("WorkHour", back_populates="volunteer", cascade="all, delete-orphan", foreign_keys="WorkHour.volunteer_id")
    service_certificates = relationship("ServiceCertificate", back_populates="volunteer", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")


class Skill(Base, BaseModel):
    __tablename__ = "skills"

    name = Column(String(100), unique=True, nullable=False)
    category = Column(String(50))
    description = Column(Text)
    icon = Column(String(255))
    is_active = Column(Boolean, nullable=False, default=True)

    volunteers = relationship("VolunteerSkill", back_populates="skill")
    project_requirements = relationship("ProjectSkillRequirement", back_populates="skill")


class VolunteerProfile(Base, BaseModel):
    __tablename__ = "volunteer_profiles"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), unique=True, nullable=False)
    id_card_no = Column(String(20))
    address = Column(String(500))
    emergency_contact = Column(String(100))
    emergency_phone = Column(String(20))
    bio = Column(Text)
    service_preferences = Column(Text)
    available_times = Column(Text)
    total_hours = Column(DECIMAL(10, 2), nullable=False, default=0)
    rating = Column(DECIMAL(3, 2), nullable=False, default=5.00)
    is_verified = Column(Boolean, nullable=False, default=False)

    user = relationship("User", back_populates="volunteer_profile")


class VolunteerSkill(Base, BaseModel):
    __tablename__ = "volunteer_skills"

    volunteer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skill_id = Column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    proficiency = Column(String(20), nullable=False, default="intermediate")
    cert_number = Column(String(100))
    years_of_exp = Column(Integer, default=0)

    volunteer = relationship("User", back_populates="skills")
    skill = relationship("Skill", back_populates="volunteers")


class UserCertificate(Base, BaseModel):
    __tablename__ = "user_certificates"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    skill_id = Column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="SET NULL"))
    cert_name = Column(String(200), nullable=False)
    cert_type = Column(String(50))
    issuer = Column(String(200))
    issue_date = Column(Date)
    expiry_date = Column(Date)
    image_url = Column(String(500), nullable=False)
    verify_status = Column(String(20), nullable=False, default="pending")
    verify_remark = Column(String(500))
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    verified_at = Column(DateTime(timezone=True))

    user = relationship("User", back_populates="certificates", foreign_keys=[user_id])


class Project(Base, BaseModel):
    __tablename__ = "projects"

    title = Column(String(200), nullable=False)
    description = Column(Text, nullable=False)
    cover_image = Column(String(500))
    category = Column(String(50))
    location = Column(String(500))
    start_date = Column(Date, nullable=False)
    end_date = Column(Date, nullable=False)
    start_time = Column(Time, nullable=False)
    end_time = Column(Time, nullable=False)
    max_volunteers = Column(Integer, nullable=False, default=10)
    current_volunteers = Column(Integer, nullable=False, default=0)
    requirements = Column(Text)
    contact_name = Column(String(100))
    contact_phone = Column(String(20))
    status = Column(String(20), nullable=False, default="draft")
    created_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)

    creator = relationship("User", back_populates="created_projects", foreign_keys=[created_by])
    skill_requirements = relationship("ProjectSkillRequirement", back_populates="project", cascade="all, delete-orphan")
    registrations = relationship("Registration", back_populates="project", cascade="all, delete-orphan")
    work_hours = relationship("WorkHour", back_populates="project", cascade="all, delete-orphan")
    service_certificates = relationship("ServiceCertificate", back_populates="project", cascade="all, delete-orphan")


class ProjectSkillRequirement(Base, BaseModel):
    __tablename__ = "project_skill_requirements"

    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    skill_id = Column(UUID(as_uuid=True), ForeignKey("skills.id", ondelete="CASCADE"), nullable=False)
    min_level = Column(String(20), nullable=False, default="beginner")
    required_count = Column(Integer, nullable=False, default=1)

    project = relationship("Project", back_populates="skill_requirements")
    skill = relationship("Skill", back_populates="project_requirements")


class Registration(Base, BaseModel):
    __tablename__ = "registrations"

    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    volunteer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    apply_remark = Column(String(500))
    register_status = Column(String(20), nullable=False, default="pending")
    review_remark = Column(String(500))
    reviewed_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    reviewed_at = Column(DateTime(timezone=True))

    project = relationship("Project", back_populates="registrations")
    volunteer = relationship("User", back_populates="registrations")
    work_hours = relationship("WorkHour", back_populates="registration", cascade="all, delete-orphan")


class WorkHour(Base, BaseModel):
    __tablename__ = "work_hours"

    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    volunteer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    registration_id = Column(UUID(as_uuid=True), ForeignKey("registrations.id", ondelete="CASCADE"), nullable=False)
    service_date = Column(Date, nullable=False)
    clock_in_time = Column(DateTime(timezone=True))
    clock_out_time = Column(DateTime(timezone=True))
    declared_hours = Column(DECIMAL(5, 2), nullable=False)
    actual_hours = Column(DECIMAL(5, 2))
    verify_status = Column(String(20), nullable=False, default="pending")
    verify_remark = Column(String(500))
    work_content = Column(Text)
    verified_by = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"))
    verified_at = Column(DateTime(timezone=True))

    project = relationship("Project", back_populates="work_hours")
    volunteer = relationship("User", back_populates="work_hours", foreign_keys=[volunteer_id])
    registration = relationship("Registration", back_populates="work_hours")


class ServiceCertificate(Base, BaseModel):
    __tablename__ = "service_certificates"

    certificate_no = Column(String(50), unique=True, nullable=False)
    volunteer_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    project_id = Column(UUID(as_uuid=True), ForeignKey("projects.id", ondelete="CASCADE"), nullable=False)
    total_hours = Column(DECIMAL(10, 2), nullable=False)
    issued_date = Column(Date, nullable=False)
    qr_code_url = Column(String(500))
    certificate_url = Column(String(500), nullable=False)
    verify_token = Column(String(100), unique=True, nullable=False)
    is_issued = Column(Boolean, nullable=False, default=True)

    volunteer = relationship("User", back_populates="service_certificates")
    project = relationship("Project", back_populates="service_certificates")


class Notification(Base, BaseModel):
    __tablename__ = "notifications"

    user_id = Column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    type = Column(String(50), nullable=False)
    title = Column(String(200), nullable=False)
    content = Column(Text)
    related_id = Column(UUID(as_uuid=True))
    is_read = Column(Boolean, nullable=False, default=False)

    user = relationship("User", back_populates="notifications")
