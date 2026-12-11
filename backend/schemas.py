from typing import List, Optional, Dict, Any
from pydantic import BaseModel

class RegisterRequest(BaseModel):
    name: str
    email: str
    password: str
    role: str  # STUDENT | MENTORFOX | COMPANY

class LoginRequest(BaseModel):
    email: str
    password: str

class ApplicationCreate(BaseModel):
    resume_filename: str
    full_name: str
    email: str
    phone: str
    college: str
    department: str
    year_of_study: str
    skills: List[str]
    compensation: str         # ANY | PAID | UNPAID | NEGOTIABLE
    work_mode: str            # REMOTE | ONSITE | HYBRID
    location: Optional[str] = None
    start_date: str
    portfolio_url: Optional[str] = None
    pay_min: Optional[int] = None
    pay_max: Optional[int] = None
    duration: Optional[str] = None
    note: Optional[str] = None
    valid_until: str          # YYYY-MM-DD

class ExpiryUpdateRequest(BaseModel):
    valid_until: str

class MentorMessageCreate(BaseModel):
    application_id: Optional[int] = None
    body: str

class CompanySettingsUpdate(BaseModel):
    accepting_requests: bool
    default_filters: Optional[Dict[str, Any]] = None

class SlotInputItem(BaseModel):
    starts_at: str
    mode: str = "ONLINE"      # ONLINE | ONSITE
    contact_or_link: Optional[str] = None
    branch_address: Optional[str] = None

class CompanyScheduleSlots(BaseModel):
    slots: List[SlotInputItem]
    company_note: Optional[str] = None

class CompanyUnbookRequest(BaseModel):
    reason: str
    note: Optional[str] = None
    new_slots: Optional[List[SlotInputItem]] = None

class PostInterviewAction(BaseModel):
    decision: str             # APPROVED | REJECTED
    note: Optional[str] = None

class MentorRelayAction(BaseModel):
    message_to_student: str
    send_email: bool = True
    update_app: bool = True

class MentorHoldAction(BaseModel):
    note_for_company: str