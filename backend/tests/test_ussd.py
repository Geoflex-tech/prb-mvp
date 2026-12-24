import os
import sys
from pathlib import Path

os.environ["DATABASE_URL"] = "sqlite:///./test_prb.db"
os.environ["ADMIN_TOKEN"] = "test-token"
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient
from sqlmodel import Session

from app.main import app
from app.db import engine, init_db
from app.models import Commodity, Price


client = TestClient(app)


def setup_module(module):
    if os.path.exists("test_prb.db"):
        os.remove("test_prb.db")
    init_db()
    with Session(engine) as session:
        potato = Commodity(slug="irish-potato", name_en="Irish Potato", unit="bag")
        maize = Commodity(slug="maize", name_en="Maize", unit="bag")
        session.add(potato)
        session.add(maize)
        session.commit()
        session.refresh(potato)
        session.refresh(maize)
        session.add(
            Price(
                commodity_id=potato.id,
                market="Jos Market",
                price_ngn=45000,
            )
        )
        session.add(
            Price(
                commodity_id=maize.id,
                market="Jos Market",
                price_ngn=32000,
            )
        )
        session.commit()


def post_ussd(text: str, phone: str = "+2348000000099"):
    return client.post(
        "/ussd",
        data={
            "sessionId": "test-session",
            "serviceCode": "*384*1234#",
            "phoneNumber": phone,
            "text": text,
        },
    )


def test_main_menu():
    response = post_ussd("")
    assert response.status_code == 200
    assert response.text.startswith("CON")
    assert "Market prices" in response.text
    assert "Weather" in response.text
    assert "Register" in response.text


def test_market_list_and_price():
    market_response = post_ussd("1")
    assert "Irish Potato" in market_response.text
    assert "Maize" in market_response.text

    price_response = post_ussd("1*1")
    assert price_response.text.startswith("END")
    assert "45,000" in price_response.text


def test_weather():
    response = post_ussd("2")
    assert response.text.startswith("END Weather - ")
    assert "Jos:" in response.text


def test_registration():
    phone = "+2349084850109"
    menu = post_ussd("3", phone=phone)
    assert menu.text.startswith("CON")
    assert "Hausa" in menu.text

    registered = post_ussd("3*2", phone=phone)
    assert registered.text == "END Registered (Hausa)"
