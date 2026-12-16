from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.config import get_settings
from app.database import get_db
from app.models import Organization, OrganizationMember, User
from app.schemas import LoginRequest, RegisterRequest
from app.security.audit import record_audit_log
from app.security.auth import (
    CurrentUserContext,
    create_access_token,
    get_current_user,
    hash_password,
    verify_password,
)
from app.security.authz import ALL_ROLES

router = APIRouter(prefix="/api/auth", tags=["Authentication"])
settings = get_settings()


@router.post("/login")
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)):
    user = db.query(User).filter(User.email == payload.email.lower()).first()
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")

    membership = db.query(OrganizationMember).filter(OrganizationMember.user_id == user.id).first()
    org_id = membership.organization_id if membership else None
    org = db.query(Organization).filter(Organization.id == org_id).first() if org_id else None

    token = create_access_token(user.id, user.email, user.role, org_id)
    record_audit_log(
        db,
        action="USER_LOGIN",
        entity_type="user",
        entity_id=user.id,
        organization_id=org_id,
        user_id=user.id,
        ip_address=request.client.host if request.client else None,
    )
    db.commit()
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "organization_id": org_id,
            "organization_name": org.name if org else None,
            "organization_type": org.org_type if org else None,
        },
    }


@router.post("/register", status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, db: Session = Depends(get_db)):
    if payload.role not in ALL_ROLES or payload.role == "admin":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Invalid or restricted registration role")
    existing = db.query(User).filter(User.email == payload.email.lower()).first()
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already registered")

    org = Organization(
        code=f"ORG-{payload.organization_name[:6].upper().replace(' ', '')}-{db.query(Organization).count() + 1}",
        name=payload.organization_name.strip(),
        org_type=payload.org_type,
        city=payload.city,
        state=payload.state,
        latitude=18.62,
        longitude=73.81,
        verified=False,
        is_synthetic=False,
    )
    db.add(org)
    db.flush()

    user = User(
        email=payload.email.lower(),
        full_name=payload.full_name.strip(),
        password_hash=hash_password(payload.password),
        role=payload.role,
        is_active=True,
        is_demo=False,
    )
    db.add(user)
    db.flush()
    db.add(OrganizationMember(organization_id=org.id, user_id=user.id, member_role=payload.role))
    record_audit_log(db, action="USER_REGISTERED", entity_type="user", entity_id=user.id, organization_id=org.id, user_id=user.id)
    db.commit()

    token = create_access_token(user.id, user.email, user.role, org.id)
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "id": user.id,
            "email": user.email,
            "full_name": user.full_name,
            "role": user.role,
            "organization_id": org.id,
            "organization_name": org.name,
            "organization_type": org.org_type,
        },
    }


@router.get("/me")
def me(ctx: CurrentUserContext = Depends(get_current_user), db: Session = Depends(get_db)):
    org = db.query(Organization).filter(Organization.id == ctx.organization_id).first() if ctx.organization_id else None
    return {
        "id": ctx.id,
        "email": ctx.email,
        "full_name": ctx.full_name,
        "role": ctx.role,
        "organization_id": ctx.organization_id,
        "organization_name": org.name if org else None,
        "organization_type": org.org_type if org else None,
        "demo_mode": settings.DEMO_MODE,
    }


@router.get("/demo-accounts")
def list_demo_accounts(db: Session = Depends(get_db)):
    if not settings.DEMO_MODE:
        return {"accounts": []}
    demo_users = db.query(User).filter(User.is_demo.is_(True)).all()
    items = []
    for u in demo_users:
        m = db.query(OrganizationMember).filter(OrganizationMember.user_id == u.id).first()
        org = db.query(Organization).filter(Organization.id == m.organization_id).first() if m else None
        items.append({
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "organization_name": org.name if org else "",
        })
    return {"accounts": items}
