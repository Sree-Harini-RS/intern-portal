from datetime import datetime
from apscheduler.schedulers.background import BackgroundScheduler
from database import SessionLocal
from models import Application, ApplicationStatus, Notification, ActivityLog, User, UserRole

def run_background_checks():
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        today_str = now.strftime("%Y-%m-%d")

        # 1. 72-hour SLA expiry -> UNDER_REVIEW becomes PROCESSING
        sla_expired = db.query(Application).filter(
            Application.status == ApplicationStatus.UNDER_REVIEW,
            Application.sla_due_at <= now
        ).all()

        mentor_users = db.query(User).filter(User.role == UserRole.MENTORFOX).all()

        for app in sla_expired:
            app.status = ApplicationStatus.PROCESSING
            db.add(ActivityLog(
                application_id=app.id,
                actor_role="SYSTEM",
                event="72h SLA Reached",
                detail="No company response within 72h; moved to PROCESSING and flagged for MentorFox."
            ))
            db.add(Notification(
                user_id=app.student_id,
                application_id=app.id,
                channel="EMAIL",
                title="Application Still Processing",
                message="72 hours have passed with no company response yet. MentorFox is actively nudging companies."
            ))
            for m in mentor_users:
                db.add(Notification(
                    user_id=m.id,
                    application_id=app.id,
                    title="SLA Attention Required",
                    message=f"Application #{app.id} ({app.full_name}) passed 72h with no company response."
                ))

        # 2. Student valid_until expiry -> EXPIRED
        open_statuses = [
            ApplicationStatus.UNDER_REVIEW,
            ApplicationStatus.PROCESSING,
            ApplicationStatus.SHORTLISTED,
            ApplicationStatus.SLOT_SELECTED,
        ]
        date_expired = db.query(Application).filter(
            Application.status.in_(open_statuses),
            Application.valid_until < today_str
        ).all()

        for app in date_expired:
            app.status = ApplicationStatus.EXPIRED
            db.add(ActivityLog(
                application_id=app.id,
                actor_role="SYSTEM",
                event="Application Expired",
                detail=f"Valid-until date ({app.valid_until}) passed; removed from company pool."
            ))
            db.add(Notification(
                user_id=app.student_id,
                application_id=app.id,
                channel="EMAIL",
                title="Internship Request Expired",
                message=f"Your request expired on {app.valid_until}. You can extend the date anytime from My Applications."
            ))

        db.commit()
    finally:
        db.close()

scheduler = BackgroundScheduler()

def start_sla_scheduler():
    if not scheduler.running:
        run_background_checks()
        scheduler.add_job(run_background_checks, "interval", hours=1)
        scheduler.start()