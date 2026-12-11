import enum
from datetime import datetime, timedelta
from sqlalchemy import Column, Integer, String, Text, Boolean, DateTime, ForeignKey, Enum, JSON
from sqlalchemy.orm import relationship
from database import Base

class UserRole(str, enum.Enum):
    STUDENT = "STUDENT"
    MENTORFOX = "MENTORFOX"
    COMPANY = "COMPANY"

class ApplicationStatus(str, enum.Enum):
    UNDER_REVIEW = "UNDER_REVIEW"
    PROCESSING = "PROCESSING"
    SHORTLISTED = "SHORTLISTED"
    SLOT_SELECTED = "SLOT_SELECTED"
    INTERVIEW_SCHEDULED = "INTERVIEW_SCHEDULED"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NO_MATCH = "NO_MATCH"
    EXPIRED = "EXPIRED"
    WITHDRAWN = "WITHDRAWN"

class ThreadState(str, enum.Enum):
    NEW = "NEW"
    HIDDEN = "HIDDEN"
    ACCEPTED_PENDING_RELAY = "ACCEPTED_PENDING_RELAY"
    SLOTS_PENDING_RELAY = "SLOTS_PENDING_RELAY"
    SLOTS_SENT = "SLOTS_SENT"
    SLOT_PICKED = "SLOT_PICKED"
    CONFIRMED = "CONFIRMED"
    FINAL_ACCEPTED_PENDING_RELAY = "FINAL_ACCEPTED_PENDING_RELAY"
    FINAL_REJECTED_PENDING_RELAY = "FINAL_REJECTED_PENDING_RELAY"
    FINAL_ACCEPTED = "FINAL_ACCEPTED"
    FINAL_REJECTED = "FINAL_REJECTED"

class SlotState(str, enum.Enum):
    OPEN = "OPEN"
    SELECTED = "SELECTED"
    CONFIRMED = "CONFIRMED"
    CANCELLED = "CANCELLED"
    PASSED = "PASSED"

class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(150), nullable=False)
    email = Column(String(150), unique=True, index=True, nullable=False)
    password_hash = Column(String(255), nullable=False)
    role = Column(Enum(UserRole), nullable=False)
    auth_token = Column(String(128), unique=True, index=True, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)

    company_profile = relationship("CompanyProfile", back_populates="user", uselist=False, cascade="all, delete-orphan")

class CompanyProfile(Base):
    __tablename__ = "company_profiles"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False)
    approved = Column(Boolean, default=False, nullable=False)
    accepting_requests = Column(Boolean, default=True, nullable=False)
    default_filters = Column(JSON, default=dict)

    user = relationship("User", back_populates="company_profile")

class Application(Base):
    __tablename__ = "applications"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    resume_filename = Column(String(255), nullable=False)
    full_name = Column(String(150), nullable=False)
    email = Column(String(150), nullable=False)
    phone = Column(String(50), nullable=False)
    college = Column(String(200), nullable=False)
    department = Column(String(150), nullable=False)
    year_of_study = Column(String(50), nullable=False)

    skills = Column(JSON, default=list)
    compensation = Column(String(30), nullable=False)  # ANY | PAID | UNPAID | NEGOTIABLE
    work_mode = Column(String(30), nullable=False)     # REMOTE | ONSITE | HYBRID
    location = Column(String(150), nullable=True)
    start_date = Column(String(50), nullable=False)
    portfolio_url = Column(String(255), nullable=True)

    pay_min = Column(Integer, nullable=True)
    pay_max = Column(Integer, nullable=True)
    duration = Column(String(60), nullable=True)
    note = Column(Text, nullable=True)
    valid_until = Column(String(20), nullable=False)   # YYYY-MM-DD

    status = Column(Enum(ApplicationStatus), default=ApplicationStatus.UNDER_REVIEW, nullable=False)
    submitted_at = Column(DateTime, default=datetime.utcnow)
    sla_due_at = Column(DateTime, default=lambda: datetime.utcnow() + timedelta(hours=72))

    student = relationship("User", foreign_keys=[student_id])
    threads = relationship("ApplicationCompanyThread", back_populates="application", cascade="all, delete-orphan")

class ApplicationCompanyThread(Base):
    __tablename__ = "application_company_threads"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False)
    company_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    state = Column(Enum(ThreadState), default=ThreadState.NEW, nullable=False)
    company_note = Column(Text, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    application = relationship("Application", back_populates="threads")
    company = relationship("User", foreign_keys=[company_id])
    slots = relationship("InterviewSlot", back_populates="thread", cascade="all, delete-orphan")

class InterviewSlot(Base):
    __tablename__ = "interview_slots"

    id = Column(Integer, primary_key=True, index=True)
    thread_id = Column(Integer, ForeignKey("application_company_threads.id"), nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False)
    company_id = Column(Integer, ForeignKey("users.id"), nullable=False)

    starts_at = Column(String(120), nullable=False)
    mode = Column(String(30), default="ONLINE", nullable=False)  # ONLINE | ONSITE
    contact_or_link = Column(String(255), nullable=True)
    branch_address = Column(String(255), nullable=True)
    state = Column(Enum(SlotState), default=SlotState.OPEN, nullable=False)
    cancel_reason = Column(String(255), nullable=True)

    thread = relationship("ApplicationCompanyThread", back_populates="slots")
    company = relationship("User", foreign_keys=[company_id])

class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True)
    channel = Column(String(20), default="IN_APP", nullable=False)  # IN_APP | EMAIL
    title = Column(String(150), nullable=False)
    message = Column(Text, nullable=False)
    is_read = Column(Boolean, default=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class ActivityLog(Base):
    __tablename__ = "activity_log"

    id = Column(Integer, primary_key=True, index=True)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=False)
    thread_id = Column(Integer, ForeignKey("application_company_threads.id"), nullable=True)
    actor_role = Column(String(30), nullable=False)
    event = Column(String(120), nullable=False)
    detail = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.utcnow)

class MentorMessage(Base):
    __tablename__ = "mentor_messages"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    application_id = Column(Integer, ForeignKey("applications.id"), nullable=True)
    body = Column(Text, nullable=False)
    status = Column(String(30), default="OPEN", nullable=False)  # OPEN | RESOLVED
    created_at = Column(DateTime, default=datetime.utcnow)

    student = relationship("User", foreign_keys=[student_id])