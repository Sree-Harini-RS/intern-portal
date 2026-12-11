from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from database import get_db
from models import User, UserRole, CompanyProfile, Notification
from schemas import RegisterRequest, LoginRequest
from auth import hash_password, verify_password, create_token, get_current_user

router = APIRouter(prefix="/auth", tags=["Authentication"])

@router.post("/register")
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    role_upper = payload.role.upper()
    if role_upper not in [r.value for r in UserRole]:
        raise HTTPException(status_code=400, detail="Role must be STUDENT, MENTORFOX, or COMPANY")

    email_clean = payload.email.strip().lower()
    if db.query(User).filter(User.email == email_clean).first():
        raise HTTPException(status_code=400, detail="Email already registered")

    token = create_token()
    user = User(
        name=payload.name.strip(),
        email=email_clean,
        password_hash=hash_password(payload.password),
        role=UserRole(role_upper),
        auth_token=token,
    )
    db.add(user)
    db.flush()

    if user.role == UserRole.COMPANY:
        db.add(CompanyProfile(user_id=user.id, approved=False, accepting_requests=True, default_filters={}))

    db.commit()
    db.refresh(user)

    return {
        "token": token,
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role.value},
    }

@router.post("/login")
def login(payload: LoginRequest, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.strip().lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Invalid email or password")

    user.auth_token = create_token()
    db.commit()
    return {
        "token": user.auth_token,
        "user": {"id": user.id, "name": user.name, "email": user.email, "role": user.role.value},
    }

@router.get("/notifications")
def get_my_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notifs = (
        db.query(Notification)
        .filter(Notification.user_id == current_user.id)
        .order_by(Notification.created_at.desc())
        .all()
    )
    unread_count = sum(1 for n in notifs if not n.is_read)
    return {"unread_count": unread_count, "notifications": notifs}

@router.post("/notifications/{notif_id}/read")
def mark_notification_read(notif_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notif = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    notif.is_read = True
    db.commit()
    return {"message": "Marked as read"}

@router.post("/notifications/read-all")
def mark_all_notifications_read(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == current_user.id, Notification.is_read == False).update({"is_read": True})
    db.commit()
    return {"message": "All notifications marked as read"}

@router.delete("/notifications/{notif_id}")
def delete_notification(notif_id: int, current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    notif = db.query(Notification).filter(Notification.id == notif_id, Notification.user_id == current_user.id).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Notification not found")
    db.delete(notif)
    db.commit()
    return {"message": "Notification deleted"}

@router.delete("/notifications")
def delete_all_notifications(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    db.query(Notification).filter(Notification.user_id == current_user.id).delete()
    db.commit()
    return {"message": "All notifications cleared"}