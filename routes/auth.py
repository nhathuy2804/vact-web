"""Authentication & Gate Password routes."""
from fastapi import APIRouter, Depends, HTTPException, Header
from sqlalchemy.orm import Session

# Import dependencies and models from app
from app import (
    get_db,
    verify_gate_password,
    get_current_user,
    create_token,
    hash_password,
    verify_password,
    password_fingerprint,
    verify_gate_password_value,
    get_secret_setting,
    get_setting,
    set_setting,
    User,
    GateCheckRequest,
    AuthRequest,
    ChangePasswordRequest,
)

router = APIRouter(tags=["auth"])

@router.post("/api/gate/verify")
async def api_gate_verify(req: GateCheckRequest, db: Session = Depends(get_db)):
    if verify_gate_password_value(req.password, db):
        return {"ok": True}
    raise HTTPException(status_code=403, detail="M?t kh?u truy c?p kh?ng ??ng.")

@router.post("/api/auth/login")
async def api_login(req: AuthRequest, db: Session = Depends(get_db), _gate=Depends(verify_gate_password)):
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.password_hash):
        raise HTTPException(status_code=401, detail="Sai t?n ??ng nh?p ho?c m?t kh?u.")
    token = create_token(user.id, user.role, password_fingerprint(user.password_hash))
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
        }
    }

@router.post("/api/auth/register")
async def api_register(req: AuthRequest, db: Session = Depends(get_db), _gate=Depends(verify_gate_password)):
    if get_setting(db, "allow_registration", "true").lower() != "true":
        raise HTTPException(status_code=403, detail="H? th?ng ?ang t?m kh?a t?nh n?ng t? ??ng k?.")
    if len(req.username.strip()) < 3:
        raise HTTPException(status_code=400, detail="T?n ??ng nh?p ph?i c? ?t nh?t 3 k? t?.")
    if len(req.password) < 6:
        raise HTTPException(status_code=400, detail="M?t kh?u ph?i c? ?t nh?t 6 k? t?.")
    if db.query(User).filter(User.username == req.username.strip()).first():
        raise HTTPException(status_code=400, detail="T?n ??ng nh?p ?? t?n t?i.")
    user = User(
        username=req.username.strip(),
        full_name=req.full_name.strip() if req.full_name else req.username.strip(),
        password_hash=hash_password(req.password),
        role="user",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_token(user.id, user.role, password_fingerprint(user.password_hash))
    return {
        "token": token,
        "user": {
            "id": user.id,
            "username": user.username,
            "full_name": user.full_name,
            "role": user.role,
        }
    }

@router.post("/api/account/password")
async def api_change_password(
    req: ChangePasswordRequest,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    if not verify_password(req.current_password, current_user.password_hash):
        raise HTTPException(status_code=400, detail="M?t kh?u hi?n t?i kh?ng ??ng.")
    if len(req.new_password) < 6:
        raise HTTPException(status_code=400, detail="M?t kh?u m?i ph?i c? ?t nh?t 6 k? t?.")
    current_user.password_hash = hash_password(req.new_password)
    db.commit()
    new_token = create_token(current_user.id, current_user.role, password_fingerprint(current_user.password_hash))
    return {"ok": True, "token": new_token}
