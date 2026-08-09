from fastapi import FastAPI

from app.api.routes import router
from app.core.errors import install_error_handlers

app = FastAPI(title="TugmaAI", version="0.1.0")
install_error_handlers(app)
app.include_router(router)
