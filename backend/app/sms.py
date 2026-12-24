import os
import httpx
from fastapi import APIRouter, Depends, Form, Header, HTTPException
from sqlmodel import Session, select
from .db import get_session
from .models import SMSLog, Commodity, Price, User
from .analytics import log_event
from .config import settings

router = APIRouter(prefix="/sms", tags=["sms"])


def _latest_price(session: Session, commodity: Commodity):
    return session.exec(
        select(Price)
        .where(Price.commodity_id == commodity.id)
        .order_by(Price.updated_at.desc())
        .limit(1)
    ).first()


def queue_sms(
    session: Session,
    phone: str,
    body: str,
    language: str = "en",
    direction: str = "out",
) -> SMSLog:
    status = "stub_queued"
    if direction == "in":
        status = "received"
    elif (
        os.getenv("AT_SMS_LIVE", "false").lower() == "true"
        and settings.at_api_key
        and settings.at_username
    ):
        try:
            r = httpx.post(
                "https://api.africastalking.com/version1/messaging",
                headers={
                    "apiKey": settings.at_api_key,
                    "Content-Type": "application/x-www-form-urlencoded",
                    "Accept": "application/json",
                },
                data={
                    "username": settings.at_username,
                    "to": phone,
                    "message": body,
                    "from": os.getenv("AT_SENDER_ID", "PRB"),
                },
                timeout=5,
            )
            status = "sent" if r.status_code in (200, 201) else f"failed_{r.status_code}"
        except Exception:
            status = "stub_queued"

    log = SMSLog(
        phone=phone,
        direction=direction,
        body=body,
        language=language,
        status=status,
    )
    session.add(log)
    session.commit()
    session.refresh(log)
    return log


def build_price_reply(session: Session, query: str, lang: str) -> str:
    q = query.lower()
    commodities = session.exec(select(Commodity).where(Commodity.active == True)).all()

    matched = None
    for c in commodities:
        if (
            c.slug.lower() in q
            or c.name_en.lower() in q
            or (c.name_local and c.name_local.lower() in q)
        ):
            matched = c
            break

    if matched:
        p = _latest_price(session, matched)
        if not p:
            return (
                f"No price for {matched.name_en} yet."
                if lang != "ha"
                else f"Babu farashi na {matched.name_local or matched.name_en} tukuna."
            )
        if lang == "ha":
            return f"{matched.name_local or matched.name_en} a {p.market}: Naira {p.price_ngn:,} kowace {matched.unit}."
        return f"{matched.name_en} at {p.market}: N{p.price_ngn:,} per {matched.unit}."

    lines = []
    for c in commodities:
        p = _latest_price(session, c)
        if p:
            if lang == "ha":
                lines.append(f"{c.name_local or c.name_en}: N{p.price_ngn:,}")
            else:
                lines.append(f"{c.name_en}: N{p.price_ngn:,}")
    if not lines:
        return "No prices available."
    header = "Farashin yanzu: " if lang == "ha" else "Current prices: "
    return header + "; ".join(lines)


@router.post("/inbound")
def sms_inbound(
    from_: str = Form(..., alias="from"),
    to: str = Form(""),
    text: str = Form(""),
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.phone == from_)).first()
    if not user:
        user = User(phone=from_, language="en")
        session.add(user)
        session.commit()
        session.refresh(user)

    lang = user.language if user.language in ("en", "ha") else "en"
    queue_sms(session, from_, text, language=lang, direction="in")

    q = text.strip().lower()

    # ---- SMS Registration ----
    if q.startswith("register") or q.startswith("rajista"):
        target_lang = lang
        if "ha" in q or "hausa" in q or q.startswith("rajista"):
            target_lang = "ha"
        elif "en" in q or "english" in q:
            target_lang = "en"

        user.language = target_lang
        user.registered = True
        session.add(user)
        session.commit()

        if target_lang == "ha":
            reply = "PRB: Rajista ya yi nasara. Yi *384*1234# don farashin kaya da yanayi."
        else:
            reply = "PRB: Registration successful. Dial *384*1234# for market prices and weather."

        queue_sms(session, from_, reply, language=target_lang, direction="out")
        log_event(session, "sms", from_, "sms_registration", "ok", target_lang)
        return {"ok": True, "reply": reply}

    # ---- SMS Price Query ----
    if any(k in q for k in ("price", "farashi", "farashin")):
        reply = build_price_reply(session, text, lang)
        queue_sms(session, from_, reply, language=lang, direction="out")
        log_event(session, "sms", from_, "sms_price_query", "ok", lang)
        return {"ok": True, "reply": reply}

    # ---- SMS Weather Query ----
    if any(k in q for k in ("weather", "yanayi")):
        from .ussd import fetch_weather_summary
        weather = fetch_weather_summary(lang)
        reply = f"Yanayi - {weather}" if lang == "ha" else f"Weather - {weather}"
        queue_sms(session, from_, reply, language=lang, direction="out")
        log_event(session, "sms", from_, "sms_weather_query", "ok", lang)
        return {"ok": True, "reply": reply}

    # ---- Help / fallback ----
    if lang == "ha":
        reply = "PRB: Yi *384*1234# don farashin kaya da yanayi."
    else:
        reply = "PRB: Dial *384*1234# for market prices and weather."
    queue_sms(session, from_, reply, language=lang, direction="out")
    log_event(session, "sms", from_, "sms_help", "ok", lang)
    return {"ok": True, "reply": reply}


@router.get("/logs")
def sms_logs(
    x_admin_token: str = Header(default=""),
    session: Session = Depends(get_session),
):
    if x_admin_token != settings.admin_token:
        raise HTTPException(status_code=401, detail="unauthorized")
    rows = session.exec(select(SMSLog).order_by(SMSLog.created_at.desc()).limit(50)).all()
    return [
        {
            "id": r.id,
            "phone": r.phone,
            "direction": r.direction,
            "language": r.language,
            "status": r.status,
            "body": r.body,
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]