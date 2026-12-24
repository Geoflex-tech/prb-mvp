from typing import Optional
from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel
from sqlmodel import Session, select
from .db import get_session
from .models import Commodity, Price, User, SMSLog
from .sms import queue_sms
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


class CommodityIn(BaseModel):
    slug: str
    name_en: str
    name_local: str = ""
    unit: str = "bag"
    active: bool = True


class CommodityPatch(BaseModel):
    name_en: Optional[str] = None
    name_local: Optional[str] = None
    unit: Optional[str] = None
    active: Optional[bool] = None


class BroadcastIn(BaseModel):
    message: str
    language: str = "all"          # "all", "en", "ha"
    registered_only: bool = True


@router.get("/stats", dependencies=[Depends(check_token)])
def admin_stats(session: Session = Depends(get_session)):
    users = session.exec(select(User)).all()
    commodities = session.exec(select(Commodity)).all()
    sms_logs = session.exec(select(SMSLog)).all()

    en_users = sum(1 for u in users if u.language == "en")
    ha_users = sum(1 for u in users if u.language == "ha")
    registered = sum(1 for u in users if u.registered)

    sms_in = sum(1 for s in sms_logs if s.direction == "in")
    sms_out = sum(1 for s in sms_logs if s.direction == "out")

    return {
        "users_total": len(users),
        "users_registered": registered,
        "users_unregistered": len(users) - registered,
        "users_english": en_users,
        "users_hausa": ha_users,
        "commodities_total": len(commodities),
        "commodities_active": sum(1 for c in commodities if c.active),
        "sms_total": len(sms_logs),
        "sms_inbound": sms_in,
        "sms_outbound": sms_out,
    }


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


@router.post("/commodities", dependencies=[Depends(check_token)])
def create_commodity(payload: CommodityIn, session: Session = Depends(get_session)):
    slug = payload.slug.strip().lower()
    if not slug:
        raise HTTPException(400, "slug is required")
    existing = session.exec(select(Commodity).where(Commodity.slug == slug)).first()
    if existing:
        raise HTTPException(400, "commodity slug already exists")
    c = Commodity(
        slug=slug,
        name_en=payload.name_en.strip(),
        name_local=payload.name_local.strip(),
        unit=payload.unit.strip() or "bag",
        active=payload.active,
    )
    session.add(c)
    session.commit()
    session.refresh(c)
    return {"ok": True, "id": c.id, "slug": c.slug}


@router.patch("/commodities/{commodity_id}", dependencies=[Depends(check_token)])
def patch_commodity(
    commodity_id: int,
    payload: CommodityPatch,
    session: Session = Depends(get_session),
):
    c = session.get(Commodity, commodity_id)
    if not c:
        raise HTTPException(404, "commodity not found")
    if payload.name_en is not None:
        c.name_en = payload.name_en.strip()
    if payload.name_local is not None:
        c.name_local = payload.name_local.strip()
    if payload.unit is not None:
        c.unit = payload.unit.strip() or "bag"
    if payload.active is not None:
        c.active = payload.active
    session.add(c)
    session.commit()
    session.refresh(c)
    return {
        "ok": True,
        "id": c.id,
        "slug": c.slug,
        "name_en": c.name_en,
        "name_local": c.name_local,
        "unit": c.unit,
        "active": c.active,
    }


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
            for u in rows[:100]
        ],
    }


@router.post("/broadcast", dependencies=[Depends(check_token)])
def broadcast_sms(payload: BroadcastIn, session: Session = Depends(get_session)):
    message = payload.message.strip()
    if not message:
        raise HTTPException(400, "message is required")
    if payload.language not in ("all", "en", "ha"):
        raise HTTPException(400, "language must be all, en, or ha")

    stmt = select(User)
    if payload.registered_only:
        stmt = stmt.where(User.registered == True)
    users = session.exec(stmt).all()

    if payload.language != "all":
        users = [u for u in users if u.language == payload.language]

    sent_count = 0
    for u in users:
        lang = u.language if u.language in ("en", "ha") else "en"
        queue_sms(session, u.phone, message, language=lang, direction="out")
        sent_count += 1

    return {
        "ok": True,
        "targeted_users": len(users),
        "queued_sms": sent_count,
        "language_filter": payload.language,
        "registered_only": payload.registered_only,
    }