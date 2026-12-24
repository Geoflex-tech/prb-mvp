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


@router.get("/commodities", dependencies=[Depends(check_token)])
def list_commodities(session: Session = Depends(get_session)):
    rows = session.exec(select(Commodity).order_by(Commodity.id)).all()
    return [
        {
            "id": c.id,
            "slug": c.slug,
            "name_en": c.name_en,
            "name_local": c.name_local,
            "unit": c.unit,
            "active": c.active,
        }
        for c in rows
    ]


@router.post("/prices", dependencies=[Depends(check_token)])
def add_price(payload: PriceIn, session: Session = Depends(get_session)):
    c = session.exec(
        select(Commodity).where(Commodity.slug == payload.commodity_slug)
    ).first()
    if not c:
        raise HTTPException(404, "commodity not found")
    p = Price(
        commodity_id=c.id,
        market=payload.market,
        price_ngn=payload.price_ngn,
        source=payload.source,
    )
    session.add(p)
    session.commit()
    session.refresh(p)
    return {"ok": True, "id": p.id}


@router.get("/prices", dependencies=[Depends(check_token)])
def list_prices(session: Session = Depends(get_session)):
    rows = session.exec(
        select(Price).order_by(Price.updated_at.desc()).limit(50)
    ).all()
    return [
        {
            "id": p.id,
            "commodity_id": p.commodity_id,
            "market": p.market,
            "price_ngn": p.price_ngn,
            "source": p.source,
            "updated_at": p.updated_at.isoformat(),
        }
        for p in rows
    ]


@router.get("/users", dependencies=[Depends(check_token)])
def list_users(session: Session = Depends(get_session)):
    rows = session.exec(select(User).order_by(User.registered_at.desc())).all()
    return {
        "count": len(rows),
        "registered_count": sum(1 for u in rows if u.registered),
        "users": [
            {
                "id": u.id,
                "phone": u.phone,
                "language": u.language,
                "registered": u.registered,
                "registered_at": u.registered_at.isoformat(),
            }
            for u in rows[:50]
        ],
    }