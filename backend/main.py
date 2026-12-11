from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from database import Base, engine, SessionLocal
from models import User, UserRole, CompanyProfile
from auth import hash_password
from routers import auth, student, hr, company
from services.sla_scheduler import start_sla_scheduler

Base.metadata.create_all(bind=engine)

app = FastAPI(title="InternPortal v3 API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(student.router)
app.include_router(hr.router)
app.include_router(company.router)

@app.on_event("startup")
def on_startup():
    start_sla_scheduler()
    db = SessionLocal()
    try:
        demo_users = [
            ("Sree Harini R S", "student@demo.com", UserRole.STUDENT, None),
            ("MentorFox Admin", "mentorfox@demo.com", UserRole.MENTORFOX, None),
            ("TechNova Systems", "technova@company.com", UserRole.COMPANY, True),
            ("CloudPeak Labs", "cloudpeak@company.com", UserRole.COMPANY, True),
            ("NexGen AI (Pending)", "nexgen@company.com", UserRole.COMPANY, False),
        ]
        for name, email, role, is_approved in demo_users:
            if not db.query(User).filter(User.email == email).first():
                u = User(
                    name=name,
                    email=email,
                    password_hash=hash_password("1234"),
                    role=role,
                )
                db.add(u)
                db.flush()
                if role == UserRole.COMPANY:
                    db.add(CompanyProfile(
                        user_id=u.id,
                        approved=bool(is_approved),
                        accepting_requests=True,
                        default_filters={},
                    ))
        db.commit()
    finally:
        db.close()

@app.get("/health")
def health_check():
    return {"status": "ok"}