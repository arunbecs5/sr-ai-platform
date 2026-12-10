"""Authentication middleware and utilities."""
from dataclasses import dataclass
from fastapi import Request, HTTPException, Depends
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from jose import jwt, JWTError
from ai_platform_runtime.config.settings import get_settings


@dataclass
class AuthContext:
    """Trusted authenticated identity context.

    Identity comes from the verified token, never from request body fields.
    """
    user_id: str
    tenant_id: str
    product_id: str
    roles: list[str]
    email: str | None = None
    name: str | None = None


security = HTTPBearer(auto_error=False)

# Cached dev UUIDs — resolved once from the database on first request
_dev_context_cache: AuthContext | None = None


async def _resolve_dev_context() -> AuthContext:
    """Resolve real UUIDs for the dev-tenant from the seed data."""
    global _dev_context_cache
    if _dev_context_cache is not None:
        return _dev_context_cache

    from ai_platform_runtime.api.dependencies.database import get_pool
    pool = get_pool()
    async with pool.acquire() as conn:
        row = await conn.fetchrow(
            """
            SELECT t.id AS tenant_id, t.product_id
            FROM platform.tenants t
            JOIN platform.products p ON p.id = t.product_id
            WHERE p.code = 'default' AND t.code = 'dev-tenant'
            """
        )

    if not row:
        raise HTTPException(
            status_code=503,
            detail="Dev tenant not found. Run Flyway migrations (V010 seed data) first.",
        )

    _dev_context_cache = AuthContext(
        user_id="dev-user",
        tenant_id=str(row["tenant_id"]),
        product_id=str(row["product_id"]),
        roles=["admin"],
        email="dev@example.com",
        name="Development User",
    )
    return _dev_context_cache


async def get_auth_context(
    request: Request,
    credentials: HTTPAuthorizationCredentials | None = Depends(security),
) -> AuthContext:
    """Extract and validate authenticated context from JWT token."""
    settings = get_settings()

    if credentials is None:
        if settings.debug:
            return await _resolve_dev_context()
        raise HTTPException(status_code=401, detail="Authentication required")

    try:
        payload = jwt.decode(
            credentials.credentials,
            settings.auth.secret_key,
            algorithms=[settings.auth.algorithm],
        )
        return AuthContext(
            user_id=payload["sub"],
            tenant_id=payload["tenant_id"],
            product_id=payload["product_id"],
            roles=payload.get("roles", []),
            email=payload.get("email"),
            name=payload.get("name"),
        )
    except (JWTError, KeyError) as e:
        raise HTTPException(status_code=401, detail=f"Invalid token: {e}")


def require_role(required_role: str):
    """Dependency that checks for a specific role."""
    async def _check(auth: AuthContext = Depends(get_auth_context)) -> AuthContext:
        if required_role not in auth.roles:
            raise HTTPException(status_code=403, detail=f"Role '{required_role}' required")
        return auth
    return _check
