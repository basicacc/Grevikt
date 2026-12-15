"""Admin API — split by concern.

Every part registers on the same ``APIRouter`` so the public surface
(``/api/admin/...``) is unchanged. Shared guards and platform probes live in
``_common``; cross-part calls are late imports to avoid an import cycle.
"""

from fastapi import APIRouter, HTTPException, Request

from ...state import is_admin, has_role_level, get_request_user_id

router = APIRouter(prefix="/api/admin", tags=["admin"])


async def _require_admin(request: Request):
    if not is_admin(request):
        raise HTTPException(403, "Admin access required")


async def _require_role(request: Request, min_role: str):
    if not has_role_level(request, min_role):
        raise HTTPException(403, f"Requires {min_role} role or higher")


async def _require_owner(request: Request):
    if not has_role_level(request, "owner"):
        raise HTTPException(403, "Owner access required")


def _actor(request: Request) -> str:
    """Who to attribute an admin action to when the audit log needs a name."""
    from ...state import get_request_user
    user = get_request_user(request)
    if user and user.get("id"):
        return user["id"]
    return get_request_user_id(request) or "unknown"
