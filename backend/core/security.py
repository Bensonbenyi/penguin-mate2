from __future__ import annotations

from fastapi import HTTPException, Request, status


DEMO_ROLE_HEADER = "x-demo-role"


def require_demo_admin(request: Request) -> None:
    role = request.headers.get(DEMO_ROLE_HEADER, "").strip().lower()
    if role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="admin demo role is required",
        )
