"""Autenticación de usuarios (CU-17)."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import create_access_token, verify_password
from app.models import Organization, User, UserRole


class CredencialesInvalidas(Exception):
    """El email no existe o la contraseña no coincide."""


def iniciar_sesion(db: Session, email: str, password: str) -> str:
    user = db.scalar(select(User).where(User.email == email))
    if user is None or not verify_password(password, user.password_hash):
        raise CredencialesInvalidas

    payload: dict = {"sub": str(user.id), "role": user.role.value}
    if user.role == UserRole.ORG:
        org = db.scalar(select(Organization).where(Organization.user_id == user.id))
        if org is not None:
            payload["organization_id"] = str(org.id)

    return create_access_token(payload)
