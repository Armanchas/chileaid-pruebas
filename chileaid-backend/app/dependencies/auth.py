"""Dependencies de FastAPI para autenticación y autorización por rol."""

from __future__ import annotations

import uuid

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.database import get_db
from app.models import Organization, OrganizationStatus, User, UserRole

# tokenUrl apunta al endpoint de login (para el flujo de Swagger).
oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")


def get_current_user(
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Resuelve el User autenticado a partir del JWT (claim `sub` = user.id).

    Lanza 401 si el token es inválido/expirado, no trae `sub` válido, o el
    usuario ya no existe.
    """
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales inválidas",
        headers={"WWW-Authenticate": "Bearer"},
    )

    payload = decode_access_token(token)
    if payload is None:
        raise credentials_exception

    sub = payload.get("sub")
    if sub is None:
        raise credentials_exception

    # `sub` viaja como string; los PK son UUID.
    try:
        user_id = uuid.UUID(sub)
    except (ValueError, TypeError):
        raise credentials_exception

    user = db.scalar(select(User).where(User.id == user_id))
    if user is None:
        raise credentials_exception
    return user


def require_role(*roles: UserRole):
    """Factory de dependency: exige que el usuario tenga uno de los `roles`.

    Uso:  Depends(require_role(UserRole.ADMIN))
          Depends(require_role(UserRole.ORG, UserRole.ADMIN))
    Lanza 403 si el rol no está permitido.
    """

    def checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="No tienes permisos para realizar esta acción",
            )
        return current_user

    return checker


def _organization_id_for_states(
    current_user: User,
    token: str,
    db: Session,
    allowed_states: tuple[OrganizationStatus, ...],
) -> uuid.UUID:
    """Valida pertenencia y estado actual de la organización del token."""
    payload = decode_access_token(token)
    org_id_raw = payload.get("organization_id") if payload else None
    if org_id_raw is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El token no tiene una organización asociada",
        )
    try:
        org_id = uuid.UUID(org_id_raw)
    except (ValueError, TypeError):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="El token no tiene una organización válida",
        )
    organization = db.scalar(
        select(Organization).where(
            Organization.id == org_id,
            Organization.user_id == current_user.id,
        )
    )
    if organization is None or organization.estado not in allowed_states:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="La organización debe estar aprobada y activa",
        )
    return organization.id


def get_current_organization_id(
    _current_user: User = Depends(require_role(UserRole.ORG)),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Las funciones operativas requieren una organización activa."""
    return _organization_id_for_states(
        _current_user, token, db, (OrganizationStatus.ACTIVA,),
    )


def get_profile_organization_id(
    current_user: User = Depends(require_role(UserRole.ORG)),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> uuid.UUID:
    """Perfil y documentos disponibles durante la acreditación pendiente."""
    return _organization_id_for_states(
        current_user, token, db,
        (OrganizationStatus.ACTIVA, OrganizationStatus.PENDIENTE),
    )


def require_active_organization_or_admin(
    current_user: User = Depends(require_role(UserRole.ORG, UserRole.ADMIN)),
    token: str = Depends(oauth2_scheme),
    db: Session = Depends(get_db),
) -> User:
    """El catálogo compartido exige aprobación a las organizaciones."""
    if current_user.role == UserRole.ORG:
        get_current_organization_id(current_user, token, db)
    return current_user
