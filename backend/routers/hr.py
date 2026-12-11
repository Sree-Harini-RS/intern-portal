import os
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from database import get_db
from models import (
    User, UserRole, CompanyProfile, Application, ApplicationStatus,
    ApplicationCompanyThread, ThreadState, SlotState,
    Notification, ActivityLog, MentorMessage
)
from schemas import MentorRelayAction, MentorHoldAction
from auth import require_role
from routers.student import recompute_application_status

router = APIRouter(prefix="/mentorfox", tags=["MentorFox Admin"])
admin_guard = require_role(UserRole.MENTORFOX)

@router.get("/dashboard")
def get_mentorfox_dashboard(current_user: User = Depends(admin_guard), db: Session = Depends(get_db)):
    pending_relay_states = [
        ThreadState.ACCEPTED_PENDING_RELAY,
        ThreadState.SLOTS_PENDING_RELAY,
        ThreadState.FINAL_ACCEPTED_PENDING_RELAY,
        ThreadState.FINAL_REJECTED_PENDING_RELAY,
    ]
    to_send_threads = (
        db.query(ApplicationCompanyThread)
        .filter(ApplicationCompanyThread.state.in_(pending_relay_states))
        .order_by(ApplicationCompanyThread.updated_at.asc())
        .all()
    )

    to_send = []
    for t in to_send_threads:
        a = t.application
        if t.state == ThreadState.SLOTS_PENDING_RELAY:
            event_label = f"{t.company.name} sent {len(t.slots)} interview slot(s)"
            default_subject = f"Interview slots from {t.company.name}"
            default_body = (
                f"Hi {a.full_name},\n\n"
                f"{t.company.name} would like to interview you for your {a.compensation}/{a.work_mode} request. "
                f"Please choose one of the available slots in My Applications.\n\n— MentorFox"
            )
            target_status = "SHORTLISTED"
        elif t.state == ThreadState.ACCEPTED_PENDING_RELAY:
            event_label = f"{t.company.name} accepted {a.full_name} ({a.compensation})"
            default_subject = f"Internship offer from {t.company.name}"
            default_body = (
                f"Hi {a.full_name},\n\n"
                f"Great news! {t.company.name} has accepted your internship request. "
                f"They can now reach out to you directly.\n\n— MentorFox"
            )
            target_status = "APPROVED"
        elif t.state == ThreadState.FINAL_ACCEPTED_PENDING_RELAY:
            event_label = f"{t.company.name}: final ACCEPT after interview"
            default_subject = f"Congratulations! Accepted by {t.company.name}"
            default_body = (
                f"Hi {a.full_name},\n\n"
                f"Following your interview, {t.company.name} has selected you for the internship!\n\n— MentorFox"
            )
            target_status = "APPROVED"
        else:
            event_label = f"{t.company.name}: final REJECT after interview"
            default_subject = f"Interview update from {t.company.name}"
            default_body = (
                f"Hi {a.full_name},\n\n"
                f"Thank you for interviewing with {t.company.name}. Unfortunately, they have decided not to move forward at this time.\n\n— MentorFox"
            )
            target_status = "REJECTED"

        to_send.append({
            "thread_id": t.id,
            "application_id": a.id,
            "student_name": a.full_name,
            "student_email": a.email,
            "compensation": a.compensation,
            "work_mode": a.work_mode,
            "company_name": t.company.name,
            "thread_state": t.state.value,
            "event_label": event_label,
            "default_subject": default_subject,
            "default_body": default_body,
            "target_status": target_status,
            "company_note": t.company_note,
            "slots": [
                {
                    "id": s.id,
                    "starts_at": s.starts_at,
                    "mode": s.mode,
                    "contact_or_link": s.contact_or_link,
                    "branch_address": s.branch_address,
                }
                for s in t.slots
                if s.state == SlotState.OPEN
            ],
        })

    all_apps = db.query(Application).order_by(Application.sla_due_at.asc()).all()
    now = datetime.utcnow()
    attention = []
    all_requests = []

    for a in all_apps:
        hrs_left = round((a.sla_due_at - now).total_seconds() / 3600)
        is_attention = a.status == ApplicationStatus.PROCESSING or (
            a.status == ApplicationStatus.UNDER_REVIEW and hrs_left <= 12
        )
        row = {
            "id": a.id,
            "full_name": a.full_name,
            "email": a.email,
            "college": a.college,
            "department": a.department,
            "skills": a.skills,
            "compensation": a.compensation,
            "work_mode": a.work_mode,
            "valid_until": a.valid_until,
            "status": a.status.value,
            "hrs_left": hrs_left,
            "resume_filename": a.resume_filename,
            "threads_summary": [
                {"company": t.company.name, "state": t.state.value}
                for t in a.threads
            ],
        }
        all_requests.append(row)
        if is_attention:
            attention.append(row)

    companies = []
    for u in db.query(User).filter(User.role == UserRole.COMPANY).order_by(User.created_at.desc()).all():
        prof = db.query(CompanyProfile).filter(CompanyProfile.user_id == u.id).first()
        companies.append({
            "user_id": u.id,
            "name": u.name,
            "email": u.email,
            "approved": prof.approved if prof else False,
            "accepting_requests": prof.accepting_requests if prof else True,
        })

    messages = [
        {
            "id": m.id,
            "student_name": m.student.name,
            "application_id": m.application_id,
            "body": m.body,
            "status": m.status,
            "created_at": m.created_at,
        }
        for m in db.query(MentorMessage).order_by(MentorMessage.created_at.desc()).all()
    ]

    logs = [
        {
            "id": l.id,
            "application_id": l.application_id,
            "actor_role": l.actor_role,
            "event": l.event,
            "detail": l.detail,
            "created_at": l.created_at,
        }
        for l in db.query(ActivityLog).order_by(ActivityLog.created_at.desc()).limit(100).all()
    ]

    return {
        "to_send": to_send,
        "attention": attention,
        "all_requests": all_requests,
        "companies": companies,
        "mentor_messages": messages,
        "activity_log": logs,
    }

@router.get("/resume/{filename}")
def view_resume_admin(filename: str, current_user: User = Depends(admin_guard)):
    safe_name = os.path.basename(filename)
    file_path = os.path.join("uploads", safe_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Resume not found")
    return FileResponse(file_path, media_type="application/pdf", headers={"X-Content-Type-Options": "nosniff"})

@router.post("/threads/{thread_id}/send-update")
def relay_send_and_update(
    thread_id: int,
    payload: MentorRelayAction,
    current_user: User = Depends(admin_guard),
    db: Session = Depends(get_db),
):
    thread = db.query(ApplicationCompanyThread).filter(ApplicationCompanyThread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    app_record = thread.application
    if thread.state == ThreadState.SLOTS_PENDING_RELAY:
        thread.state = ThreadState.SLOTS_SENT
        notif_title = f"Interview Slots from {thread.company.name}"
    elif thread.state in (ThreadState.ACCEPTED_PENDING_RELAY, ThreadState.FINAL_ACCEPTED_PENDING_RELAY):
        thread.state = ThreadState.FINAL_ACCEPTED
        notif_title = f"Accepted by {thread.company.name}!"
    elif thread.state == ThreadState.FINAL_REJECTED_PENDING_RELAY:
        thread.state = ThreadState.FINAL_REJECTED
        notif_title = f"Interview Decision from {thread.company.name}"
    else:
        raise HTTPException(status_code=400, detail="Thread is not pending MentorFox relay")

    if payload.update_app:
        recompute_application_status(app_record)

    db.add(Notification(
        user_id=app_record.student_id,
        application_id=app_record.id,
        channel="EMAIL" if payload.send_email else "IN_APP",
        title=notif_title,
        message=payload.message_to_student.strip()
    ))
    db.add(ActivityLog(
        application_id=app_record.id,
        thread_id=thread.id,
        actor_role="MENTORFOX",
        event="MentorFox Relayed Update",
        detail=f"Sent update for {thread.company.name} to {app_record.full_name} (status: {app_record.status.value})."
    ))
    db.commit()
    return {"message": "Relayed to student and updated My Applications"}

@router.post("/threads/{thread_id}/hold")
def hold_with_company_note(
    thread_id: int,
    payload: MentorHoldAction,
    current_user: User = Depends(admin_guard),
    db: Session = Depends(get_db),
):
    thread = db.query(ApplicationCompanyThread).filter(ApplicationCompanyThread.id == thread_id).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    db.add(Notification(
        user_id=thread.company_id,
        application_id=thread.application_id,
        channel="EMAIL",
        title="MentorFox Question on Your Action",
        message=payload.note_for_company.strip()
    ))
    db.add(ActivityLog(
        application_id=thread.application_id,
        thread_id=thread.id,
        actor_role="MENTORFOX",
        event="MentorFox Placed Hold",
        detail=f"Asked {thread.company.name}: {payload.note_for_company.strip()}"
    ))
    db.commit()
    return {"message": "Hold note sent to company"}

@router.post("/applications/{app_id}/nudge")
def nudge_companies(app_id: int, current_user: User = Depends(admin_guard), db: Session = Depends(get_db)):
    app_record = db.query(Application).filter(Application.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    opted_in = db.query(CompanyProfile).filter(
        CompanyProfile.approved == True,
        CompanyProfile.accepting_requests == True
    ).all()

    for prof in opted_in:
        db.add(Notification(
            user_id=prof.user_id,
            application_id=app_id,
            channel="EMAIL",
            title="MentorFox Nudge: Candidate Waiting",
            message=f"{app_record.full_name} ({app_record.compensation}/{app_record.work_mode}) is waiting in the pool."
        ))

    db.add(ActivityLog(
        application_id=app_id,
        actor_role="MENTORFOX",
        event="MentorFox Nudged Companies",
        detail=f"Sent reminder to {len(opted_in)} opted-in company/companies."
    ))
    db.commit()
    return {"message": f"Nudged {len(opted_in)} company/companies"}

@router.post("/applications/{app_id}/no-match")
def mark_no_match(app_id: int, current_user: User = Depends(admin_guard), db: Session = Depends(get_db)):
    app_record = db.query(Application).filter(Application.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Application not found")

    app_record.status = ApplicationStatus.NO_MATCH
    db.add(Notification(
        user_id=app_record.student_id,
        application_id=app_id,
        channel="EMAIL",
        title="No Suitable Match Found",
        message="No matching company was found within the window. You can extend your valid-until date to try again."
    ))
    db.add(ActivityLog(
        application_id=app_id,
        actor_role="MENTORFOX",
        event="Marked NO_MATCH",
        detail="MentorFox closed request as NO_MATCH."
    ))
    db.commit()
    return {"message": "Marked as NO_MATCH"}

@router.post("/companies/{company_user_id}/approve")
def toggle_company_approval(
    company_user_id: int,
    approved: bool = True,
    current_user: User = Depends(admin_guard),
    db: Session = Depends(get_db),
):
    prof = db.query(CompanyProfile).filter(CompanyProfile.user_id == company_user_id).first()
    if not prof:
        raise HTTPException(status_code=404, detail="Company profile not found")
    prof.approved = approved
    db.commit()
    return {"message": f"Company approval set to {approved}"}

@router.post("/messages/{msg_id}/resolve")
def resolve_mentor_message(msg_id: int, current_user: User = Depends(admin_guard), db: Session = Depends(get_db)):
    msg = db.query(MentorMessage).filter(MentorMessage.id == msg_id).first()
    if not msg:
        raise HTTPException(status_code=404, detail="Message not found")
    msg.status = "RESOLVED"
    db.commit()
    return {"message": "Message marked resolved"}

@router.get("/stats")
def get_mentorfox_stats(current_user: User = Depends(admin_guard), db: Session = Depends(get_db)):
    pending_relay_states = [
        ThreadState.ACCEPTED_PENDING_RELAY,
        ThreadState.SLOTS_PENDING_RELAY,
        ThreadState.FINAL_ACCEPTED_PENDING_RELAY,
        ThreadState.FINAL_REJECTED_PENDING_RELAY,
    ]
    to_send = db.query(ApplicationCompanyThread).filter(ApplicationCompanyThread.state.in_(pending_relay_states)).count()

    sla_breaches = db.query(Application).filter(Application.status == ApplicationStatus.PROCESSING).count()

    total_active_statuses = [
        ApplicationStatus.UNDER_REVIEW,
        ApplicationStatus.PROCESSING,
        ApplicationStatus.SHORTLISTED,
        ApplicationStatus.SLOT_SELECTED,
        ApplicationStatus.INTERVIEW_SCHEDULED,
    ]
    total_active = db.query(Application).filter(Application.status.in_(total_active_statuses)).count()

    pending_companies = db.query(CompanyProfile).filter(CompanyProfile.approved == False).count()

    open_messages = db.query(MentorMessage).filter(MentorMessage.status == "OPEN").count()

    return {
        "to_send": to_send,
        "sla_breaches": sla_breaches,
        "total_active": total_active,
        "pending_companies": pending_companies,
        "open_messages": open_messages,
    }