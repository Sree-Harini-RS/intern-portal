import os
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from database import get_db
from models import (
    User, UserRole, CompanyProfile, Application, ApplicationStatus,
    ApplicationCompanyThread, ThreadState, InterviewSlot, SlotState,
    Notification, ActivityLog
)
from schemas import CompanySettingsUpdate, CompanyScheduleSlots, CompanyUnbookRequest, PostInterviewAction
from auth import require_role
from routers.student import recompute_application_status

router = APIRouter(prefix="/company", tags=["Company"])
company_guard = require_role(UserRole.COMPANY)

def get_or_create_profile(user: User, db: Session) -> CompanyProfile:
    prof = db.query(CompanyProfile).filter(CompanyProfile.user_id == user.id).first()
    if not prof:
        prof = CompanyProfile(user_id=user.id, approved=False, accepting_requests=True, default_filters={})
        db.add(prof)
        db.commit()
        db.refresh(prof)
    return prof

def get_or_create_thread(app_id: int, company_id: int, db: Session) -> ApplicationCompanyThread:
    thread = db.query(ApplicationCompanyThread).filter(
        ApplicationCompanyThread.application_id == app_id,
        ApplicationCompanyThread.company_id == company_id
    ).first()
    if not thread:
        thread = ApplicationCompanyThread(application_id=app_id, company_id=company_id, state=ThreadState.NEW)
        db.add(thread)
        db.flush()
    return thread

@router.get("/settings")
def get_company_settings(current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    prof = get_or_create_profile(current_user, db)
    return {
        "approved": prof.approved,
        "accepting_requests": prof.accepting_requests,
        "default_filters": prof.default_filters or {},
    }

@router.put("/settings")
def update_company_settings(
    payload: CompanySettingsUpdate,
    current_user: User = Depends(company_guard),
    db: Session = Depends(get_db),
):
    prof = get_or_create_profile(current_user, db)
    prof.accepting_requests = payload.accepting_requests
    if payload.default_filters is not None:
        prof.default_filters = payload.default_filters
    db.commit()
    return {"message": "Company request settings saved"}

@router.get("/pool")
def browse_request_pool(current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    prof = get_or_create_profile(current_user, db)
    if not prof.approved:
        return {"blocked_reason": "PENDING_APPROVAL", "requests": []}
    if not prof.accepting_requests:
        return {"blocked_reason": "OPTED_OUT", "requests": []}

    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    active_statuses = [
        ApplicationStatus.UNDER_REVIEW,
        ApplicationStatus.PROCESSING,
        ApplicationStatus.SHORTLISTED,
        ApplicationStatus.SLOT_SELECTED,
        ApplicationStatus.INTERVIEW_SCHEDULED,
    ]
    apps = (
        db.query(Application)
        .filter(Application.status.in_(active_statuses), Application.valid_until >= today_str)
        .order_by(Application.valid_until.asc())
        .all()
    )

    threads_by_app = {
        t.application_id: t
        for t in db.query(ApplicationCompanyThread).filter(ApplicationCompanyThread.company_id == current_user.id).all()
    }

    requests = []
    for a in apps:
        thread = threads_by_app.get(a.id)
        # Rejected (HIDDEN) requests never reappear for this company
        if thread and thread.state in (ThreadState.HIDDEN, ThreadState.FINAL_REJECTED, ThreadState.FINAL_REJECTED_PENDING_RELAY):
            continue

        unlocked = thread is not None and thread.state in (
            ThreadState.ACCEPTED_PENDING_RELAY,
            ThreadState.CONFIRMED,
            ThreadState.FINAL_ACCEPTED_PENDING_RELAY,
            ThreadState.FINAL_ACCEPTED,
        )

        requests.append({
            "id": a.id,
            "full_name": a.full_name,
            "college": a.college,
            "department": a.department,
            "year_of_study": a.year_of_study,
            "skills": a.skills,
            "compensation": a.compensation,
            "work_mode": a.work_mode,
            "location": a.location,
            "start_date": a.start_date,
            "portfolio_url": a.portfolio_url,
            "pay_min": a.pay_min,
            "pay_max": a.pay_max,
            "duration": a.duration,
            "note": a.note,
            "valid_until": a.valid_until,
            "resume_filename": a.resume_filename,
            "thread_state": thread.state.value if thread else "NEW",
            "contact_unlocked": unlocked,
            "email": a.email if unlocked else None,
            "phone": a.phone if unlocked else None,
        })

    return {"blocked_reason": None, "requests": requests}

@router.get("/resume/{filename}")
def view_resume_company(filename: str, current_user: User = Depends(company_guard)):
    safe_name = os.path.basename(filename)
    file_path = os.path.join("uploads", safe_name)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="Resume not found")
    return FileResponse(file_path, media_type="application/pdf", headers={"X-Content-Type-Options": "nosniff"})

@router.post("/requests/{app_id}/reject")
def silent_reject_request(app_id: int, current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    app_record = db.query(Application).filter(Application.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Request not found")

    thread = get_or_create_thread(app_id, current_user.id, db)
    thread.state = ThreadState.HIDDEN

    db.add(ActivityLog(
        application_id=app_id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event="Company Silent Reject",
        detail=f"{current_user.name} hid Request #{app_id} from its pool (student not notified)."
    ))
    db.commit()
    return {"message": "Request hidden from your list"}

@router.post("/requests/{app_id}/accept")
def direct_accept_request(app_id: int, current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    app_record = db.query(Application).filter(Application.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Request not found")
    if app_record.compensation.upper() == "PAID":
        raise HTTPException(status_code=400, detail="Paid requests require an interview before Accept")

    thread = get_or_create_thread(app_id, current_user.id, db)
    thread.state = ThreadState.ACCEPTED_PENDING_RELAY

    db.add(ActivityLog(
        application_id=app_id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event="Company Direct Accept (Queued)",
        detail=f"{current_user.name} accepted {app_record.full_name} ({app_record.compensation}); awaiting MentorFox relay."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_id,
            title="Action Needed: Company Accepted Student",
            message=f"{current_user.name} accepted {app_record.full_name}. Review & send first message in Queue."
        ))
    db.commit()
    return {"message": "Accept sent to MentorFox for relay"}

@router.post("/requests/{app_id}/schedule-slots")
def schedule_interview_slots(
    app_id: int,
    payload: CompanyScheduleSlots,
    current_user: User = Depends(company_guard),
    db: Session = Depends(get_db),
):
    app_record = db.query(Application).filter(Application.id == app_id).first()
    if not app_record:
        raise HTTPException(status_code=404, detail="Request not found")
    if not payload.slots:
        raise HTTPException(status_code=400, detail="Add at least one future slot")

    for item in payload.slots:
        mode = item.mode.upper()
        if mode == "ONLINE" and not (item.contact_or_link or "").strip():
            raise HTTPException(status_code=400, detail="Online slots require a meeting link or phone contact")
        if mode == "ONSITE" and not (item.branch_address or "").strip():
            raise HTTPException(status_code=400, detail="On-site slots require a branch address")

    thread = get_or_create_thread(app_id, current_user.id, db)
    if payload.company_note:
        thread.company_note = payload.company_note.strip()

    # If slots were already relayed once (e.g., adding new slots after unbook), keep SLOTS_SENT; otherwise queue for MentorFox first message
    already_relayed = thread.state in (ThreadState.SLOTS_SENT, ThreadState.SLOT_PICKED, ThreadState.CONFIRMED)
    if not already_relayed:
        thread.state = ThreadState.SLOTS_PENDING_RELAY

    for item in payload.slots:
        db.add(InterviewSlot(
            thread_id=thread.id,
            application_id=app_id,
            company_id=current_user.id,
            starts_at=item.starts_at,
            mode=item.mode.upper(),
            contact_or_link=item.contact_or_link.strip() if item.contact_or_link else None,
            branch_address=item.branch_address.strip() if item.branch_address else None,
            state=SlotState.OPEN,
        ))

    db.add(ActivityLog(
        application_id=app_id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event="Company Created Slots",
        detail=f"{current_user.name} offered {len(payload.slots)} slot(s) for {app_record.full_name}."
    ))

    if already_relayed:
        db.add(Notification(
            user_id=app_record.student_id,
            application_id=app_id,
            channel="EMAIL",
            title="New Interview Slots Added",
            message=f"{current_user.name} added {len(payload.slots)} new interview slot(s) in My Applications."
        ))
    else:
        for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
            db.add(Notification(
                user_id=m.id,
                application_id=app_id,
                title="Action Needed: Slots Offered",
                message=f"{current_user.name} offered {len(payload.slots)} slot(s) to {app_record.full_name}. Review & send."
            ))

    db.commit()
    return {"message": "Slots submitted"}

@router.get("/interviews")
def get_company_interviews(current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    threads = (
        db.query(ApplicationCompanyThread)
        .filter(
            ApplicationCompanyThread.company_id == current_user.id,
            ApplicationCompanyThread.state != ThreadState.NEW,
            ApplicationCompanyThread.state != ThreadState.HIDDEN,
        )
        .order_by(ApplicationCompanyThread.updated_at.desc())
        .all()
    )

    items = []
    for t in threads:
        a = t.application
        unlocked = t.state in (
            ThreadState.ACCEPTED_PENDING_RELAY,
            ThreadState.CONFIRMED,
            ThreadState.FINAL_ACCEPTED_PENDING_RELAY,
            ThreadState.FINAL_ACCEPTED,
        )
        items.append({
            "thread_id": t.id,
            "application_id": a.id,
            "full_name": a.full_name,
            "college": a.college,
            "department": a.department,
            "compensation": a.compensation,
            "work_mode": a.work_mode,
            "state": t.state.value,
            "company_note": t.company_note,
            "email": a.email if unlocked else None,
            "phone": a.phone if unlocked else None,
            "slots": [
                {
                    "id": s.id,
                    "starts_at": s.starts_at,
                    "mode": s.mode,
                    "contact_or_link": s.contact_or_link,
                    "branch_address": s.branch_address,
                    "state": s.state.value,
                    "cancel_reason": s.cancel_reason,
                }
                for s in t.slots
            ],
        })
    return items

@router.post("/slots/{slot_id}/confirm")
def confirm_student_slot(slot_id: int, current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    slot = db.query(InterviewSlot).filter(InterviewSlot.id == slot_id, InterviewSlot.company_id == current_user.id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")
    if slot.state != SlotState.SELECTED:
        raise HTTPException(status_code=400, detail="Only a student-selected slot can be confirmed")

    slot.state = SlotState.CONFIRMED
    thread = slot.thread
    thread.state = ThreadState.CONFIRMED
    app_record = thread.application
    recompute_application_status(app_record)

    detail_loc = slot.contact_or_link if slot.mode == "ONLINE" else slot.branch_address
    db.add(ActivityLog(
        application_id=app_record.id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event="Interview Slot Confirmed",
        detail=f"{current_user.name} confirmed {slot.starts_at} ({slot.mode}: {detail_loc}) for {app_record.full_name}."
    ))
    db.add(Notification(
        user_id=app_record.student_id,
        application_id=app_record.id,
        channel="EMAIL",
        title="Interview Confirmed!",
        message=f"{current_user.name} confirmed {slot.starts_at} ({slot.mode} — {detail_loc})."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_record.id,
            title="Interview Confirmed (Copied)",
            message=f"{current_user.name} confirmed interview with {app_record.full_name} on {slot.starts_at}."
        ))

    db.commit()
    return {"message": "Slot confirmed"}

@router.post("/slots/{slot_id}/unbook")
def unbook_slot(
    slot_id: int,
    payload: CompanyUnbookRequest,
    current_user: User = Depends(company_guard),
    db: Session = Depends(get_db),
):
    slot = db.query(InterviewSlot).filter(InterviewSlot.id == slot_id, InterviewSlot.company_id == current_user.id).first()
    if not slot:
        raise HTTPException(status_code=404, detail="Slot not found")

    reason_text = payload.reason.strip()
    if payload.note and payload.note.strip():
        reason_text = f"{reason_text} — {payload.note.strip()}"

    slot.state = SlotState.CANCELLED
    slot.cancel_reason = reason_text
    thread = slot.thread

    if payload.new_slots:
        for item in payload.new_slots:
            db.add(InterviewSlot(
                thread_id=thread.id,
                application_id=thread.application_id,
                company_id=current_user.id,
                starts_at=item.starts_at,
                mode=item.mode.upper(),
                contact_or_link=item.contact_or_link,
                branch_address=item.branch_address,
                state=SlotState.OPEN,
            ))

    thread.state = ThreadState.SLOTS_SENT
    app_record = thread.application
    app_record.status = ApplicationStatus.SHORTLISTED

    db.add(ActivityLog(
        application_id=app_record.id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event="Company Unbooked Slot",
        detail=f"{current_user.name} unbooked {slot.starts_at}. Reason: {reason_text}"
    ))
    db.add(Notification(
        user_id=app_record.student_id,
        application_id=app_record.id,
        channel="EMAIL",
        title="Interview Slot Unbooked — Pick Another Slot",
        message=f"{current_user.name} cannot do {slot.starts_at} ({reason_text}). Please select another slot in My Applications."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_record.id,
            title="Attention: Company Unbooked Slot",
            message=f"{current_user.name} unbooked {app_record.full_name} ({reason_text})."
        ))

    db.commit()
    return {"message": "Slot unbooked and student notified"}

@router.post("/threads/{thread_id}/post-interview")
def post_interview_decision(
    thread_id: int,
    payload: PostInterviewAction,
    current_user: User = Depends(company_guard),
    db: Session = Depends(get_db),
):
    thread = db.query(ApplicationCompanyThread).filter(
        ApplicationCompanyThread.id == thread_id,
        ApplicationCompanyThread.company_id == current_user.id
    ).first()
    if not thread:
        raise HTTPException(status_code=404, detail="Thread not found")

    app_record = thread.application
    if app_record.compensation.upper() == "PAID" and thread.state != ThreadState.CONFIRMED:
        raise HTTPException(status_code=400, detail="Paid requests require a confirmed interview before final decision")

    decision = payload.decision.upper()
    if payload.note:
        thread.company_note = payload.note.strip()

    if decision == "APPROVED":
        thread.state = ThreadState.FINAL_ACCEPTED_PENDING_RELAY
        ev = "Post-Interview Accept (Queued)"
    elif decision == "REJECTED":
        thread.state = ThreadState.FINAL_REJECTED_PENDING_RELAY
        ev = "Post-Interview Reject (Queued)"
    else:
        raise HTTPException(status_code=400, detail="Decision must be APPROVED or REJECTED")

    db.add(ActivityLog(
        application_id=app_record.id,
        thread_id=thread.id,
        actor_role="COMPANY",
        event=ev,
        detail=f"{current_user.name} recorded {decision} after interview for {app_record.full_name}; queued for MentorFox relay."
    ))
    for m in db.query(User).filter(User.role == UserRole.MENTORFOX).all():
        db.add(Notification(
            user_id=m.id,
            application_id=app_record.id,
            title=f"Final Decision Ready: {decision}",
            message=f"{current_user.name} decided {decision} for {app_record.full_name}. Review & send in Queue."
        ))

    db.commit()
    return {"message": "Decision queued for MentorFox relay"}

@router.get("/stats")
def get_company_stats(current_user: User = Depends(company_guard), db: Session = Depends(get_db)):
    threads = db.query(ApplicationCompanyThread).filter(ApplicationCompanyThread.company_id == current_user.id).all()
    total_reviewed = len(threads)
    active_interviews = sum(1 for t in threads if t.state in (ThreadState.SLOTS_PENDING_RELAY, ThreadState.SLOTS_SENT, ThreadState.SLOT_PICKED, ThreadState.CONFIRMED))
    accepted = sum(1 for t in threads if t.state in (ThreadState.FINAL_ACCEPTED, ThreadState.FINAL_ACCEPTED_PENDING_RELAY, ThreadState.ACCEPTED_PENDING_RELAY))

    prof = db.query(CompanyProfile).filter(CompanyProfile.user_id == current_user.id).first()
    today_str = datetime.utcnow().strftime("%Y-%m-%d")
    pool_count = 0
    if prof and prof.approved and prof.accepting_requests:
        active_statuses = [ApplicationStatus.UNDER_REVIEW, ApplicationStatus.PROCESSING, ApplicationStatus.SHORTLISTED, ApplicationStatus.SLOT_SELECTED, ApplicationStatus.INTERVIEW_SCHEDULED]
        pool_count = db.query(Application).filter(Application.status.in_(active_statuses), Application.valid_until >= today_str).count()

    return {"total_reviewed": total_reviewed, "active_interviews": active_interviews, "accepted": accepted, "pool_count": pool_count}