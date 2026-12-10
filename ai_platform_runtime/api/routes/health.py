"""Health check endpoints."""
from fastapi import APIRouter
from ai_platform_runtime.api.dependencies.database import get_pool

router = APIRouter(tags=["health"])


@router.get("/health")
async def health_check():
    """Basic liveness check."""
    return {"status": "healthy", "service": "ai-platform"}


@router.get("/health/ready")
async def readiness_check():
    """Readiness check verifying database connectivity."""
    checks = {}

    try:
        pool = get_pool()
        async with pool.acquire() as conn:
            await conn.fetchval("SELECT 1")
        checks["postgres"] = "ok"
    except Exception as e:
        checks["postgres"] = f"error: {e}"

    all_ok = all(v == "ok" for v in checks.values())
    return {
        "status": "ready" if all_ok else "degraded",
        "checks": checks,
    }
