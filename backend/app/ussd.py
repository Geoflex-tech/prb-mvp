from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Form, Depends
from fastapi.responses import PlainTextResponse
from sqlmodel import Session, select
from .db import get_session
from .models import Commodity, Price, User
from .sms import queue_sms

router = APIRouter()

LANG_MAP = {"1": "en", "2": "ha"}
LANG_LABEL = {"en": "English", "ha": "Hausa"}


def main_menu(user: User) -> str:
    if user.registered and user.language == "ha":
        return (
            "CON PRB - Plateau Rural Bridge\n"
            "1. Farashin kaya\n"
            "2. Yanayi\n"
            "3. Yi rajista\n"
        )
    return (
        "CON PRB - Plateau Rural Bridge\n"
        "1. Market prices\n"
        "2. Weather\n"
        "3. Register\n"
    )


def get_latest_price(session: Session, commodity_id: int):
    stmt = (
        select(Price)
        .where(Price.commodity_id == commodity_id)
        .order_by(Price.updated_at.desc())
        .limit(1)
    )
    return session.exec(stmt).first()


def weather_code_desc(code) -> str:
    if code is None:
        return "clear"
    if code == 0:
        return "clear sky"
    if code in (1, 2):
        return "partly cloudy"
    if code == 3:
        return "overcast"
    if code in (45, 48):
        return "foggy"
    if 51 <= code <= 57:
        return "light drizzle"
    if 61 <= code <= 67:
        return "rain"
    if 71 <= code <= 77:
        return "snow"
    if 80 <= code <= 82:
        return "rain showers"
    if 95 <= code <= 99:
        return "thunderstorm"
    return "mixed conditions"


def fetch_weather_summary() -> str:
    try:
        r = httpx.get(
            "https://api.open-meteo.com/v1/forecast",
            params={
                "latitude": 9.8965,
                "longitude": 8.8583,
                "current": "temperature_2m,weather_code",
                "timezone": "Africa/Lagos",
            },
            timeout=2.5,
        )
        if r.status_code == 200:
            cur = r.json().get("current", {})
            temp = cur.get("temperature_2m")
            desc = weather_code_desc(cur.get("weather_code"))
            if temp is not None:
                return f"Jos: {round(temp)}C, {desc}. Carry rain gear if cloudy."
    except Exception:
        pass
    return "Jos: ~28C, partly cloudy. Light rain possible tomorrow."


@router.post("/ussd", response_class=PlainTextResponse)
def ussd_handler(
    sessionId: str = Form(...),
    serviceCode: str = Form(...),
    phoneNumber: str = Form(...),
    text: str = Form(""),
    session: Session = Depends(get_session),
):
    steps = [s for s in text.split("*") if s != ""]

    user = session.exec(select(User).where(User.phone == phoneNumber)).first()
    if not user:
        user = User(phone=phoneNumber)
        session.add(user)
        session.commit()
        session.refresh(user)

    if len(steps) == 0:
        return main_menu(user)

    choice = steps[0]

    # ---- Level 1 ----
    if len(steps) == 1:
        if choice == "1":
            commodities = session.exec(
                select(Commodity).where(Commodity.active == True)
            ).all()
            if not commodities:
                return "END No prices available yet."
            if user.registered and user.language == "ha":
                lines = ["CON Zabi kaya:"]
                for i, c in enumerate(commodities, 1):
                    lines.append(f"{i}. {c.name_local or c.name_en}")
                return "\n".join(lines)
            lines = ["CON Choose a commodity:"]
            for i, c in enumerate(commodities, 1):
                lines.append(f"{i}. {c.name_en}")
            return "\n".join(lines)

        if choice == "2":
            return f"END Weather - {fetch_weather_summary()}"

        if choice == "3":
            return (
                "CON Register for SMS alerts.\n"
                "Choose language:\n"
                "1. English\n"
                "2. Hausa\n"
                "3. Cancel"
            )

        return "END Invalid choice."

    # ---- Level 2: Market price ----
    if choice == "1" and len(steps) == 2:
        try:
            idx = int(steps[1]) - 1
        except ValueError:
            return "END Invalid input."
        commodities = session.exec(
            select(Commodity).where(Commodity.active == True)
        ).all()
        if not (0 <= idx < len(commodities)):
            return "END Invalid choice."
        c = commodities[idx]
        p = get_latest_price(session, c.id)
        if not p:
            return f"END No price for {c.name_en} yet."
        updated_at = p.updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        age_hours = int(
            (datetime.now(timezone.utc) - updated_at).total_seconds() / 3600
        )
        return (
            f"END {c.name_en} - {p.market}\n"
            f"N{p.price_ngn:,} per {c.unit}\n"
            f"Updated {age_hours}h ago"
        )

    # ---- Level 2: Registration ----
    if choice == "3" and len(steps) == 2:
        sub = steps[1]
        if sub == "3":
            return "END Registration cancelled."
        if sub in LANG_MAP:
            user.language = LANG_MAP[sub]
            user.registered = True
            session.add(user)
            session.commit()
            label = LANG_LABEL[user.language]
            welcome = (
                "PRB: Rajista ya yi nasara. Yi *384*1234# don farashin kaya da yanayi."
                if user.language == "ha"
                else "PRB: Registration successful. Dial *384*1234# for market prices and weather."
            )
            queue_sms(session, phoneNumber, welcome, language=user.language, direction="out")
            return f"END Registered ({label}). You will receive alerts."
        return "END Invalid choice."

    return "END Session ended."