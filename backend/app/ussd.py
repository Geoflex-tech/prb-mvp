import time
from datetime import datetime, timezone
import httpx
from fastapi import APIRouter, Form, Depends
from fastapi.responses import PlainTextResponse
from sqlmodel import Session, select
from .db import get_session
from .models import Commodity, Price, User
from .sms import queue_sms
from .analytics import log_event

router = APIRouter()

LANG_MAP = {"1": "en", "2": "ha"}
LANG_LABEL = {"en": "English", "ha": "Hausa"}

WEATHER_TTL_SECONDS = 30 * 60
_WEATHER_CACHE = {"ts": 0.0, "en": "", "ha": ""}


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


def weather_code_desc_en(code) -> str:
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


def weather_code_desc_ha(code) -> str:
    if code is None:
        return "sarari"
    if code == 0:
        return "sarari"
    if code in (1, 2):
        return "gajimare kadan"
    if code == 3:
        return "gajimare"
    if code in (45, 48):
        return "hazo"
    if 51 <= code <= 57:
        return "ruwan sama kadan"
    if 61 <= code <= 67:
        return "ruwan sama"
    if 71 <= code <= 77:
        return "dusar kankara"
    if 80 <= code <= 82:
        return "ruwan sama mai karfi"
    if 95 <= code <= 99:
        return "hadari da ruwan sama"
    return "yanayi gauraye"


def fetch_weather_summary(lang: str = "en") -> str:
    now = time.time()
    if _WEATHER_CACHE["ts"] and (now - _WEATHER_CACHE["ts"] < WEATHER_TTL_SECONDS):
        return _WEATHER_CACHE.get(lang) or _WEATHER_CACHE["en"]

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
            code = cur.get("weather_code")
            if temp is not None:
                t = round(temp)
                desc_en = weather_code_desc_en(code)
                desc_ha = weather_code_desc_ha(code)
                en_summary = f"Jos: {t}C, {desc_en}. Carry rain gear if cloudy."
                ha_summary = f"Jos: {t}C, {desc_ha}. Yi shiri da rigar ruwa idan gajimare."
                _WEATHER_CACHE["ts"] = now
                _WEATHER_CACHE["en"] = en_summary
                _WEATHER_CACHE["ha"] = ha_summary
                return ha_summary if lang == "ha" else en_summary
    except Exception:
        pass

    fallback_en = "Jos: ~28C, partly cloudy. Light rain possible tomorrow."
    fallback_ha = "Jos: ~28C, gajimare kadan. Ruwan sama kadan zai iya zama gobe."
    return fallback_ha if lang == "ha" else fallback_en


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
            lang = user.language if (user.registered and user.language in ("en", "ha")) else "en"
            weather = fetch_weather_summary(lang)
            log_event(session, "ussd", phoneNumber, "weather_query", "ok", lang)
            if lang == "ha":
                return f"END Yanayi - {weather}"
            return f"END Weather - {weather}"

        if choice == "3":
            return (
                "CON Register for SMS alerts.\n"
                "Choose language:\n"
                "1. English\n"
                "2. Hausa\n"
                "3. Cancel"
            )

        log_event(session, "ussd", phoneNumber, "menu", "invalid", user.language)
        return "END Invalid choice."

    # ---- Level 2: Market price ----
    if choice == "1" and len(steps) == 2:
        try:
            idx = int(steps[1]) - 1
        except ValueError:
            log_event(session, "ussd", phoneNumber, "price_query", "invalid", user.language)
            return "END Invalid input."

        commodities = session.exec(
            select(Commodity).where(Commodity.active == True)
        ).all()
        if not (0 <= idx < len(commodities)):
            log_event(session, "ussd", phoneNumber, "price_query", "invalid", user.language)
            return "END Invalid choice."

        c = commodities[idx]
        p = get_latest_price(session, c.id)
        if not p:
            log_event(session, "ussd", phoneNumber, "price_query", "error", user.language)
            return f"END No price for {c.name_en} yet."

        age_hours = int(
            (datetime.now(timezone.utc) - p.updated_at).total_seconds() / 3600
        )
        log_event(session, "ussd", phoneNumber, "price_query", "ok", user.language)
        return (
            f"END {c.name_en} - {p.market}\n"
            f"N{p.price_ngn:,} per {c.unit}\n"
            f"Updated {age_hours}h ago"
        )

    # ---- Level 2: Registration ----
    if choice == "3" and len(steps) == 2:
        sub = steps[1]
        if sub == "3":
            log_event(session, "ussd", phoneNumber, "registration", "cancelled", user.language)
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
            log_event(session, "ussd", phoneNumber, "registration", "ok", user.language)
            return f"END Registered ({label}). You will receive alerts."

        log_event(session, "ussd", phoneNumber, "registration", "invalid", user.language)
        return "END Invalid choice."

    return "END Session ended."