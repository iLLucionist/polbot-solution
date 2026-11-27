"""Health endpoints for the probes of the Container App."""

from fastapi import APIRouter


def create_health_router() -> APIRouter:
    """Return the routes /health/live and /health/ready, each answering 200."""
    router = APIRouter(prefix="/health")

    @router.get("/live")
    async def live() -> dict[str, str]:
        """Answer while the process serves requests."""
        return {"status": "ok"}

    # Uvicorn serves no request before the lifespan has initialised the Teams SDK,
    # so an answer here means the app is ready.
    @router.get("/ready")
    async def ready() -> dict[str, str]:
        """Answer once startup, including the Teams SDK, has finished."""
        return {"status": "ok"}

    return router
