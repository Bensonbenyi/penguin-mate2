from __future__ import annotations

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from core.config import get_settings
from routers.chat import router as chat_router
from routers.init import router as init_router
from routers.knowledge import router as knowledge_router
from routers.pending import router as pending_router
from services.runtime import initialize_phase2_services, reset_phase2_services
from state.memory import memory_state


def create_app() -> FastAPI:
    settings = get_settings()

    app = FastAPI(title="penguin-mate backend", version="0.1.0")
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origins,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    def on_startup() -> None:
        # Runtime in-memory state is reset on each service startup by design.
        memory_state.reset()
        initialize_phase2_services(settings)

    @app.on_event("shutdown")
    def on_shutdown() -> None:
        reset_phase2_services()

    @app.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    app.include_router(init_router)
    app.include_router(chat_router)
    app.include_router(knowledge_router)
    app.include_router(pending_router)
    return app


app = create_app()
