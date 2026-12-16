from typing import Iterable
from fastapi import Depends, HTTPException, status

from app.security.auth import CurrentUserContext, get_current_user

ALL_ROLES = {
    "maintenance_engineer",
    "procurement_manager",
    "supplier",
    "storekeeper",
    "dispatcher",
    "admin",
}


def require_roles(*allowed_roles: str):
    allowed = set(allowed_roles)

    def _dependency(ctx: CurrentUserContext = Depends(get_current_user)) -> CurrentUserContext:
        if ctx.role not in allowed and ctx.role != "admin":
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail=f"Role '{ctx.role}' is not authorized. Required: {sorted(allowed)}",
            )
        return ctx

    return _dependency


def enforce_org_access(ctx: CurrentUserContext, target_org_id: int, allow_admin: bool = True) -> None:
    if allow_admin and ctx.role == "admin":
        return
    if ctx.organization_id != target_org_id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Organization isolation violation: access denied to another organization's private resource",
        )


def ensure_any_role(ctx: CurrentUserContext, roles: Iterable[str]) -> None:
    if ctx.role not in set(roles) and ctx.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=f"Insufficient permissions for role '{ctx.role}'",
        )
