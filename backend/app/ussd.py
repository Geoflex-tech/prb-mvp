from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Form
from fastapi.responses import PlainTextResponse
from sqlmodel import Session, select

from .db import get_session
from .models import Commodity, Price, User


router = APIRouter()


def main_menu() -> str:
    return (
        "CON PRB — Plateau Rural Bridge\n"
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


def registration_menu(phone_number: str) -> str:
    return (
        "CON Register your number\n"
        f"{phone_number}\n"
        "1. English\n"
        "2. Hausa"
    )


@router.post("/ussd", response_class=PlainTextResponse)
def ussd_handler(
    sessionId: str = Form(...),
    serviceCode: str = Form(...),
    phoneNumber: str = Form(...),
    text: str = Form(""),
    session: Session = Depends(get_session),
):
    steps = [step for step in text.split("*") if step != ""]

    user = session.exec(select(User).where(User.phone == phoneNumber)).first()
    if not user:
        user = User(phone=phoneNumber)
        session.add(user)
        session.commit()
        session.refresh(user)

    if not steps:
        return main_menu()

    choice = steps[0]

    if len(steps) == 1:
        if choice == "1":
            commodities = session.exec(
                select(Commodity).where(Commodity.active == True)
            ).all()
            if not commodities:
                return "END No prices available yet."
            lines = ["CON Choose a commodity:"]
            for index, commodity in enumerate(commodities, 1):
                lines.append(f"{index}. {commodity.name_en}")
            return "\n".join(lines)

        if choice == "2":
            return (
                "END Weather - Jos: sunny, 28C\n"
                "Light rain is possible tomorrow afternoon."
            )

        if choice == "3":
            return registration_menu(phoneNumber)

        return "END Invalid choice."

    if choice == "1" and len(steps) == 2:
        try:
            index = int(steps[1]) - 1
        except ValueError:
            return "END Invalid input."

        commodities = session.exec(
            select(Commodity).where(Commodity.active == True)
        ).all()
        if not 0 <= index < len(commodities):
            return "END Invalid choice."

        commodity = commodities[index]
        price = get_latest_price(session, commodity.id)
        if not price:
            return f"END No price for {commodity.name_en} yet."

        updated_at = price.updated_at
        if updated_at.tzinfo is None:
            updated_at = updated_at.replace(tzinfo=timezone.utc)
        age_hours = max(
            0,
            int((datetime.now(timezone.utc) - updated_at).total_seconds() / 3600),
        )
        return (
            f"END {commodity.name_en} - {price.market}\n"
            f"N{price.price_ngn:,} per {commodity.unit}\n"
            f"Updated {age_hours}h ago"
        )

    if choice == "3" and len(steps) == 2:
        language_choices = {"1": "English", "2": "Hausa"}
        language = language_choices.get(steps[1])
        if not language:
            return "END Invalid language."

        user.language = language.lower()
        user.registered = True
        session.add(user)
        session.commit()
        return f"END Registered ({language})"

    return "END Session ended."
