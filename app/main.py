import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.middleware import AuthMiddleware, RequestTimingMiddleware
from app.routers import auth, conversations, messages
from app.ws import router as ws_router

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger("whisper")

app = FastAPI(title="Whisper API", version="0.1.0")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Catch unhandled exceptions at the top level and return a clean JSON 500."""
    logger.exception("Unhandled error on %s %s", request.method, request.url.path, exc_info=exc)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error"},
    )


# Middleware executes in reverse registration order (last added = outermost):
# CORSMiddleware -> RequestTimingMiddleware -> AuthMiddleware -> Route Handler
app.add_middleware(AuthMiddleware)
app.add_middleware(RequestTimingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(auth.router)
app.include_router(conversations.router)
app.include_router(messages.router)
app.include_router(ws_router.router)


@app.get("/health")
async def health_check() -> dict[str, str]:
    """Public health check endpoint."""
    return {"status": "ok", "app": "whisper"}
