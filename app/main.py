from fastapi import FastAPI

from app.api.scan import router as scans_router
from app.core.monitoring import router as metrics_router

app = FastAPI(title="ARRAN CONTROL CENTER")

app.include_router(scans_router)
app.include_router(metrics_router)

@app.get("/")
def root():
    return {"owner": "อารัญ คหาปนะ", "service": "ARRAN CONTROL CENTER", "status": "OK"}

@app.get("/health")
def health():
    return {"status": "ok", "service": "arran-control-center"}
