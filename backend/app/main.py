from contextlib import asynccontextmanager
from fastapi import FastAPI
from .db import init_db
from . import ussd, admin

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="PRB MVP", lifespan=lifespan)
app.include_router(ussd.router, tags=["ussd"])
app.include_router(admin.router)

@app.get("/health")
def health():
    return {"status": "ok"}