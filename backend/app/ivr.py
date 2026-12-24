import os
from xml.sax.saxutils import escape
from fastapi import APIRouter, Depends, Form, Query
from fastapi.responses import Response
from sqlmodel import Session, select
from .db import get_session
from .models import Commodity, User
from .sms import queue_sms
from .analytics import log_event
from .ussd import fetch_weather_summary, get_latest_price

router = APIRouter(prefix="/ivr", tags=["ivr"])

PROMPTS = {
    "en": {
        "lang": "Welcome to Plateau Rural Bridge. Press 1 for English. Press 2 for Hausa.",
        "main": "Press 1 for market prices. Press 2 for weather. Press 3 to register for SMS alerts.",
        "market": "Choose a commodity: ",
        "invalid": "Invalid choice. Please try again.",
        "noinput": "No input received.",
        "registered": "Registration successful. You will receive SMS alerts.",
        "weather_prefix": "Weather: ",
        "no_price": "No price available for this commodity yet.",
    },
    "ha": {
        "lang": "Barka da zuwa Plateau Rural Bridge. Danna 1 don Turanci. Danna 2 don Hausa.",
        "main": "Danna 1 don farashin kaya. Danna 2 don yanayi. Danna 3 don yin rajista don sako na SMS.",
        "market": "Zabi kaya: ",
        "invalid": "Zabi ba daidai ba. Sake gwadawa.",
        "noinput": "Ba a sami amsa ba.",
        "registered": "Rajista ya yi nasara. Za ka sami sako na SMS.",
        "weather_prefix": "Yanayi: ",
        "no_price": "Babu farashi na wannan kaya tukuna.",
    },
}


def callback_url(stage: str) -> str:
    base = os.getenv("PUBLIC_BASE_URL", "").rstrip("/")
    return f"{base}/ivr?stage={stage}"


def say_or_play(text: str, lang: str, key: str = "") -> str:
    use_audio = os.getenv("IVR_USE_AUDIO", "false").lower() == "true"
    base = os.getenv("IVR_AUDIO_BASE_URL", "").rstrip("/")
    if use_audio and base and key:
        return f'<Play url="{escape(base)}/{lang}/{key}.mp3"/>'
    return f"<Say>{escape(text)}</Say>"


def xml_response(inner: str) -> Response:
    return Response(content=f"<Response>{inner}</Response>", media_type="application/xml")


def get_digits(prompt: str, lang: str, next_stage: str, key: str = "menu") -> Response:
    action = callback_url(next_stage)
    inner = (
        f'<GetDigits timeout="10" numDigits="1" action="{escape(action)}">'
        f"{say_or_play(prompt, lang, key)}"
        f"</GetDigits>"
        f"{say_or_play(PROMPTS[lang]['noinput'], lang, 'noinput')}"
    )
    return xml_response(inner)


def market_list_prompt(session: Session, lang: str) -> str:
    commodities = session.exec(select(Commodity).where(Commodity.active == True)).all()
    parts = [PROMPTS[lang]["market"]]
    for i, c in enumerate(commodities, 1):
        name = c.name_en if lang != "ha" else (c.name_local or c.name_en)
        if lang == "ha":
            parts.append(f"Danna {i} don {name}.")
        else:
            parts.append(f"Press {i} for {name}.")
    return " ".join(parts)


@router.post("")
def ivr_handler(
    callerNumber: str = Form(...),
    sessionState: str = Form("new"),
    dtmfDigits: str = Form(""),
    destinationNumber: str = Form(""),
    sessionId: str = Form(""),
    isActive: str = Form("true"),
    stage: str = Query("start"),
    session: Session = Depends(get_session),
):
    user = session.exec(select(User).where(User.phone == callerNumber)).first()
    if not user:
        user = User(phone=callerNumber, language="en")
        session.add(user)
        session.commit()
        session.refresh(user)

    lang = user.language if user.language in ("en", "ha") else "en"
    digits = dtmfDigits.strip()

    if stage == "start":
        log_event(session, "ivr", callerNumber, "ivr_call_started", "ok", lang)
        if user.registered:
            return get_digits(PROMPTS[lang]["main"], lang, "main", "main")
        return get_digits(PROMPTS["en"]["lang"], "en", "lang", "lang")

    if stage == "lang":
        if digits == "1":
            user.language = "en"
            lang = "en"
        elif digits == "2":
            user.language = "ha"
            lang = "ha"
        else:
            log_event(session, "ivr", callerNumber, "ivr_language_set", "invalid", lang)
            return xml_response(
                f"{say_or_play(PROMPTS['en']['invalid'], 'en', 'invalid')}"
                f'<Redirect>{escape(callback_url("start"))}</Redirect>'
            )
        session.add(user)
        session.commit()
        log_event(session, "ivr", callerNumber, "ivr_language_set", "ok", lang)
        return get_digits(PROMPTS[lang]["main"], lang, "main", "main")

    if stage == "main":
        if digits == "1":
            prompt = market_list_prompt(session, lang)
            return get_digits(prompt, lang, "market", "market")

        if digits == "2":
            weather = fetch_weather_summary(lang)
            text = PROMPTS[lang]["weather_prefix"] + weather
            log_event(session, "ivr", callerNumber, "ivr_weather_query", "ok", lang)
            return xml_response(f"{say_or_play(text, lang, 'weather')}<Hangup/>")

        if digits == "3":
            user.registered = True
            session.add(user)
            session.commit()
            welcome = (
                "PRB: Rajista ya yi nasara. Yi *384*1234# don farashin kaya da yanayi."
                if lang == "ha"
                else "PRB: Registration successful. Dial *384*1234# for market prices and weather."
            )
            queue_sms(session, callerNumber, welcome, language=lang, direction="out")
            log_event(session, "ivr", callerNumber, "ivr_registration", "ok", lang)
            return xml_response(
                f"{say_or_play(PROMPTS[lang]['registered'], lang, 'registered')}<Hangup/>"
            )

        log_event(session, "ivr", callerNumber, "ivr_menu", "invalid", lang)
        return xml_response(
            f"{say_or_play(PROMPTS[lang]['invalid'], lang, 'invalid')}"
            f'<Redirect>{escape(callback_url("main"))}</Redirect>'
        )

    if stage == "market":
        commodities = session.exec(select(Commodity).where(Commodity.active == True)).all()
        try:
            idx = int(digits) - 1
        except ValueError:
            log_event(session, "ivr", callerNumber, "ivr_price_query", "invalid", lang)
            return xml_response(
                f"{say_or_play(PROMPTS[lang]['invalid'], lang, 'invalid')}<Hangup/>"
            )

        if not (0 <= idx < len(commodities)):
            log_event(session, "ivr", callerNumber, "ivr_price_query", "invalid", lang)
            return xml_response(
                f"{say_or_play(PROMPTS[lang]['invalid'], lang, 'invalid')}<Hangup/>"
            )

        c = commodities[idx]
        p = get_latest_price(session, c.id)
        if not p:
            log_event(session, "ivr", callerNumber, "ivr_price_query", "error", lang)
            return xml_response(
                f"{say_or_play(PROMPTS[lang]['no_price'], lang, 'noprice')}<Hangup/>"
            )

        if lang == "ha":
            name = c.name_local or c.name_en
            text = f"{name} a {p.market} yana naira {p.price_ngn:,} kowace {c.unit}."
        else:
            text = f"{c.name_en} at {p.market} costs {p.price_ngn:,} naira per {c.unit}."

        log_event(session, "ivr", callerNumber, "ivr_price_query", "ok", lang)
        return xml_response(f"{say_or_play(text, lang, 'price')}<Hangup/>")

    log_event(session, "ivr", callerNumber, "ivr_unknown_stage", "error", lang)
    return xml_response(f"{say_or_play(PROMPTS[lang]['invalid'], lang, 'invalid')}<Hangup/>")