from fastapi import FastAPI

from app.api.scans import router as scans_router
from app.core.monitoring import router as metrics_router

app = FastAPI()

app.include_router(scans_router)
app.include_router(metrics_router)
