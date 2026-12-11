from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import (
    User, UserRole, Application, ApplicationStatus,
    ApplicationCompanyThread, ThreadState, InterviewSlot, SlotState,
    Notification, ActivityLog, MentorMessage
)
from schemas import ApplicationCreate, ExpiryUpdateRequest, MentorMessageCreate
from services.pdf_security import validate_and_save_pdf
from services.resume_parser import parse_resume
from auth import require_role

router = APIRouter(prefix="/student", tags=["Student"])
student_guard = require_role(UserRole.STUDENT)

STATUS_PRIORITY = {
    ApplicationStatus.APPROVED: 10,
    ApplicationStatus.INTERVIEW_SCHEDULED: 9,
    ApplicationStatus.SLOT_SELECTED: 8,
    ApplicationStatus.SHORTLISTED: 7,
    ApplicationStatus.PROCESSING: 6,
    ApplicationStatus.UNDER_REVIEW: 5,
    ApplicationStatus.REJECTED: 4,
    ApplicationStatus.NO_MATCH: 3,
    ApplicationStatus.EXPIRED: 2,
    ApplicationStatus.WITHDRAWN: 1,
}

def recompute_application_status(app_record: Application):
    if app_record.status in (ApplicationStatus.WITHDRAWN, ApplicationStatus.EXPIRED, ApplicationStatus.NO_MATCH):
        return
    states = [t.state for t in app_record.threads]
    if ThreadState.FINAL_ACCEPTED in states:
        app_record.status = ApplicationStatus.APPROVED
    elif ThreadState.CONFIRMED in states:
        app_record.status = ApplicationStatus.INTERVIEW_SCHEDULED
    elif ThreadState.SLOT_PICKED in states:
        app_record.status = ApplicationStatus.SLOT_SELECTED
    elif ThreadState.SLOTS_SENT in states:
        app_record.status = ApplicationStatus.SHORTLISTED
    elif states and all(s in (ThreadState.FINAL_REJECTED, ThreadState.HIDDEN) for s in states):
        if ThreadState.FINAL_REJECTED in states:
            app_record.status = ApplicationStatus.REJECTED

@router.post("/upload-resume")
async def upload_resume(file: UploadFile = File(...), current_user: User = Depends(student_guard)):
    safe_filename, file_path = await validate_and_save_pdf(file)
    parsed_data = parse_resume(file_path)
    return {"resume_filename": safe_filename, "parsed_data": parsed_data}

@router.post("/apply")
def submit_application(
    payload: ApplicationCreate,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    if payload.pay_min is not None and payload.pay_max is not None and payload.pay_min > payload.pay_max:
        raise HTTPException(status_code=400, detail="Minimum pay cannot exceed maximum pay")

    today = datetime.utcnow().date()
    try:
        valid_date = datetime.strptime(payload.valid_until, "%Y-%m-%d").date()
    except ValueError:
        raise HTTPException(status_code=400, detail="Invalid valid_until date format")

    if valid_date <= today:
        raise HTTPException(status_code=400, detail="Valid-until date must be at least tomorrow")
    if valid_date > today + timedelta(days=185):
        raise HTTPException(status_code=400, detail="Valid-until date cannot exceed 6 months")

    app_record = Application(**payload.model_dump(), student_id=current_user.id)
    db.add(app_record)
    db.flush()

    db.add(ActivityLog(
        application_id=app_record.id,
        actor_role="STUDENT",
        event="Application Submitted",
        detail=f"{app_record.full_name} submitted {app_record.compensation}/{app_record.work_mode} request (valid until {app_record.valid_until})."
    ))
    db.add(Notification(
        user_id=current_user.id,
        application_id=app_record.id,
        channel="EMAIL",
        title="Application Receipt",
        message=f"Your internship request is live in the MentorFox queue and company pool until {app_record.valid_until}."
    ))
    db.commit()
    db.refresh(app_record)
    return {"message": "Application submitted", "application_id": app_record.id}

@router.get("/applications")
def get_student_applications(current_user: User = Depends(student_guard), db: Session = Depends(get_db)):
    apps = (
        db.query(Application)
        .filter(Application.student_id == current_user.id)
        .order_by(Application.submitted_at.desc())
        .all()
    )

    visible_thread_states = {
        ThreadState.SLOTS_SENT,
        ThreadState.SLOT_PICKED,
        ThreadState.CONFIRMED,
        ThreadState.FINAL_ACCEPTED,
        ThreadState.FINAL_REJECTED,
    }

    result = []
    for a in apps:
        visible_threads = []
        for t in a.threads:
            # Silent pre-interview rejects (HIDDEN) and un-relayed actions are NEVER shown to student
            if t.state not in visible_thread_states:
                continue
            visible_threads.append({
                "thread_id": t.id,
                "company_name": t.company.name,
                "state": t.state.value,
                "company_note": t.company_note,
                "slots": [
                    {
                        "id": s.id,
                        "starts_at": s.starts_at,
                        "mode": s.mode,
                        "contact_or_link": s.contact_or_link if s.state == SlotState.CONFIRMED else None,
                        "branch_address": s.branch_address,
                        "state": s.state.value,
                        "cancel_reason": s.cancel_reason,
                    }
                    for s in t.slots
                    if s.state in (SlotState.OPEN, SlotState.SELECTED, SlotState.CONFIRMED, SlotState.CANCELLED)
                ],
            })

        result.append({
            "id": a.id,
            "full_name": a.full_name,
            "skills": a.skills,
            "compensation": a.compensation,
            "work_mode": a.work_mode,
            "location": a.location,
            "start_date": a.start_date,
            "pay_min": a.pay_min,
            "pay_max": a.pay_max,
            "duration": a.duration,
            "valid_until": a.valid_until,
            "status": a.status.value,
            "submitted_at": a.submitted_at,
            "sla_due_at": a.sla_due_at,
            "threads": visible_threads,
        })
    return result

@router.post("/slots/{slot_id}/select")
def select_interview_slot(
    slot_id: int,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    slot = db.query(InterviewSlot).filter(InterviewSlot.id == slot_id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

    app_record = db.query(Application).filter(Application.id == slot.application_id).first()
    if app_record.student_id != current_user.id:
        raise HTTPException(status_code=403, detail="Not your application")
    if slot.state != SlotState.OPEN:
        raise HTTPException(status_code=400, detail="This slot is no longer available")

    thread = slot.thread
    # Release any previously selected (unconfirmed) slot on this thread if student changes pick
    for s in thread.slots:
        if s.state == SlotState.SELECTED:
            s.state = SlotState.OPEN

    slot.state = SlotState.SELECTED
    thread.state = ThreadState.SLOT_PICKED
    recompute_application_status(app_record)

    db.add(ActivityLog(
        application_id=app_record.id,
        thread_id=thread.id,
        actor_role="STUDENT",
        event="Student Picked Slot",
        detail=f"{app_record.full_name} selected {slot.starts_at} ({slot.mode}) with {thread.company.name}."
    ))
    db.add(Notification(
        user_id=thread.company_id,
        application_id=app_record.id,
        channel="EMAIL",
        title="Student Selected Interview Slot",
        message=f"{app_record.full_name} picked {slot.starts_at} ({slot.mode}). Please confirm or unbook in Interviews."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_record.id,
            title="Slot Picked (Copied)",
            message=f"{app_record.full_name} picked {slot.starts_at} with {thread.company.name}."
        ))

    db.commit()
    return {"message": "Slot selected; waiting for company confirmation"}

@router.patch("/applications/{app_id}/expiry")
def update_application_expiry(
    app_id: int,
    payload: ExpiryUpdateRequest,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    app_record = db.query(Application).filter(Application.id == app_id, Application.student_id == current_user.id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    today = datetime.utcnow().date()
    valid_date = datetime.strptime(payload.valid_until, "%Y-%m-%d").date()
    if valid_date <= today or valid_date > today + timedelta(days=185):
        raise HTTPException(status_code=400, detail="Valid-until must be between tomorrow and 6 months ahead")

    app_record.valid_until = payload.valid_until
    if app_record.status in (ApplicationStatus.EXPIRED, ApplicationStatus.NO_MATCH):
        app_record.status = ApplicationStatus.PROCESSING

    db.add(ActivityLog(
        application_id=app_record.id,
        actor_role="STUDENT",
        event="Expiry Updated",
        detail=f"Valid-until updated to {app_record.valid_until}."
    ))
    db.commit()
    return {"message": "Valid-until date updated", "valid_until": app_record.valid_until}

@router.post("/applications/{app_id}/withdraw")
def withdraw_application(
    app_id: int,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    app_record = db.query(Application).filter(Application.id == app_id, Application.student_id == current_user.id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    app_record.status = ApplicationStatus.WITHDRAWN
    db.add(ActivityLog(
        application_id=app_record.id,
        actor_role="STUDENT",
        event="Request Taken Down",
        detail="Student withdrew request from the company pool (active interviews continue)."
    ))
    db.add(Notification(
        user_id=current_user.id,
        application_id=app_record.id,
        channel="EMAIL",
        title="Request Withdrawn",
        message="Your request was removed from the company pool. Any interviews already confirmed will continue."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_record.id,
            title="Student Withdrew Request",
            message=f"{app_record.full_name} took down Request #{app_record.id}."
        ))
    db.commit()
    return {"message": "Application taken down from pool"}

@router.post("/mentor-message")
def send_mentor_message(
    payload: MentorMessageCreate,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    if not payload.body.strip():
        raise HTTPException(status_code=400, detail="Message cannot be empty")

    msg = MentorMessage(
        student_id=current_user.id,
        application_id=payload.application_id,
        body=payload.body.strip(),
    )
    db.add(msg)
    if payload.application_id:
        db.add(ActivityLog(
            application_id=payload.application_id,
            actor_role="STUDENT",
            event="Message to MentorFox",
            detail=payload.body.strip()
        ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=payload.application_id,
            title="New Student Mentor Message",
            message=f"{current_user.name}: {payload.body.strip()[:100]}"
        ))
    db.commit()
    return {"message": "Sent to MentorFox"}

@router.get("/applications/{app_id}/timeline")
def get_application_timeline(
    app_id: int,
    current_user: User = Depends(student_guard),
    db: Session = Depends(get_db),
):
    app_record = db.query(Application).filter(Application.id == app_id, Application.student_id == current_user.id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    logs = (
        db.query(ActivityLog)
        .filter(ActivityLog.application_id == app_id)
        .order_by(ActivityLog.created_at.desc())
        .all()
    )
    return [
        {
            "id": l.id,
            "event": l.event,
            "detail": l.detail,
            "actor_role": l.actor_role,
            "created_at": l.created_at.isoformat() if l.created_at else None,
        }
        for l in logs
    ]

@router.get("/stats")
def get_student_stats(current_user: User = Depends(student_guard), db: Session = Depends(get_db)):
    apps = db.query(Application).filter(Application.student_id == current_user.id).all()
    total = len(apps)
    active = sum(1 for a in apps if a.status in (ApplicationStatus.UNDER_REVIEW, ApplicationStatus.PROCESSING, ApplicationStatus.SHORTLISTED, ApplicationStatus.SLOT_SELECTED, ApplicationStatus.INTERVIEW_SCHEDULED))
    approved = sum(1 for a in apps if a.status == ApplicationStatus.APPROVED)
    interviews = sum(1 for a in apps if a.status in (ApplicationStatus.INTERVIEW_SCHEDULED, ApplicationStatus.SLOT_SELECTED, ApplicationStatus.SHORTLISTED))
    return {"total": total, "active": active, "approved": approved, "interviews": interviews}