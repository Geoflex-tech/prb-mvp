from datetime import datetime, timezone
from fastapi import APIRouter, Form, Depends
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

@router.post("/ussd", response_class=PlainTextResponse)
def ussd_handler(
    sessionId: str = Form(...),
    serviceCode: str = Form(...),
    phoneNumber: str = Form(...),
    text: str = Form(""),
    session: Session = Depends(get_session),
):
    steps = [s for s in text.split("*") if s != ""]

    # silently register the user on first contact
    if not session.exec(select(User).where(User.phone == phoneNumber)).first():
        session.add(User(phone=phoneNumber))
        session.commit()

    if len(steps) == 0:
        return main_menu()

    choice = steps[0]

    # ---- level 1: main menu ----
    if len(steps) == 1:
        if choice == "1":
            commodities = session.exec(select(Commodity).where(Commodity.active == True)).all()
            if not commodities:
                return "END No prices available yet."
            lines = ["CON Choose a commodity:"]
            for i, c in enumerate(commodities, 1):
                lines.append(f"{i}. {c.name_en}")
            return "\n".join(lines)
        if choice == "2":
            return "END Weather: sunny, 28C, light rain tomorrow afternoon over Plateau."
        if choice == "3":
            return f"CON Register this number?\n{phoneNumber}\n1. Yes\n2. Cancel"
        return "END Invalid choice."

    # ---- level 2: commodity selection ----
    if choice == "1" and len(steps) == 2:
        try:
            idx = int(steps[1]) - 1
        except ValueError:
            return "END Invalid input."
        commodities = session.exec(select(Commodity).where(Commodity.active == True)).all()
        if not (0 <= idx < len(commodities)):
            return "END Invalid choice."
        c = commodities[idx]
        p = get_latest_price(session, c.id)
        if not p:
            return f"END No price for {c.name_en} yet."
        age_hours = int((datetime.now(timezone.utc) - p.updated_at).total_seconds() / 3600)
        return (
            f"END {c.name_en} — {p.market}\n"
            f"N{p.price_ngn:,} per {c.unit}\n"
            f"Updated {age_hours}h ago"
        )

    # ---- level 2: registration confirmation ----
    if choice == "3" and len(steps) == 2:
        if steps[1] == "1":
            return "END Registered. Thank you."
        return "END Cancelled."

    return "END Session ended."