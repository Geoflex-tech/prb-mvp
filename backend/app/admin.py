from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from .db import get_session
from .models import Commodity, Price, User
from .config import settings

router = APIRouter(prefix="/admin", tags=["admin"])

def check_token(x_admin_token: str = Header(default="")):
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="unauthorized")

class PriceIn(BaseModel):
    commodity_slug: str
    market: str = "Jos Market"
    price_ngn: int
    source: str = "manual"

@router.post("/prices", dependencies=[Depends(check_token)])
def add_price(payload: PriceIn, session: Session = Depends(get_session)):
    c = session.exec(select(Commodity).where(Commodity.slug == payload.commodity_slug)).first()
    if not c:
        raise HTTPException(404, "commodity not found")
    p = Price(commodity_id=c.id, market=payload.market, price_ngn=payload.price_ngn, source=payload.source)
    session.add(p)
    session.commit()
    session.refresh(p)
    return {"ok": True, "id": p.id}

@router.get("/prices", dependencies=[Depends(check_token)])
def list_prices(session: Session = Depends(get_session)):
    return session.exec(select(Price).order_by(Price.updated_at.desc()).limit(50)).all()

@router.get("/users/count", dependencies=[Depends(check_token)])
def user_count(session: Session = Depends(get_session)):
    return {"count": len(session.exec(select(User)).all())}