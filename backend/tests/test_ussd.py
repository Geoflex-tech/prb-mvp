import os
import sys

os.environ["DATABASE_URL"] = "sqlite:///./test_prb.db"
os.environ["ADMIN_TOKEN"] = "test-token"

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "backend"))

from fastapi.testclient import TestClient
from sqlmodel import Session, select
from app.main import app
from app.db import engine, init_db
from app.models import Commodity, Price, SMSLog, User
from app.ussd import _WEATHER_CACHE

client = TestClient(app)


def setup_module(module):
    if os.path.exists("test_prb.db"):
        os.remove("test_prb.db")
    init_db()
    with Session(engine) as s:
        potato = Commodity(slug="irish-potato", name_en="Irish Potato", name_local="Dankalin Irish", unit="bag")
        maize = Commodity(slug="maize", name_en="Maize", name_local="Masara", unit="bag")
        s.add(potato)
        s.add(maize)
        s.commit()
        s.refresh(potato)
        s.refresh(maize)
        s.add(Price(commodity_id=potato.id, market="Jos Market", price_ngn=45000))
        s.add(Price(commodity_id=maize.id, market="Jos Market", price_ngn=32000))
        s.commit()


def _post(text: str, phone: str = "+2348000000099"):
    return client.post(
        "/ussd",
        data={
            "sessionId": "test-session",
            "serviceCode": "*384*1234#",
            "phoneNumber": phone,
            "text": text,
        },
    )


def test_health():
    assert client.get("/health").json()["status"] == "ok"


def test_main_menu():
    r = _post("")
    assert r.status_code == 200
    assert r.text.startswith("CON")
    assert "Market prices" in r.text
    assert "Weather" in r.text
    assert "Register" in r.text


def test_market_list():
    r = _post("1")
    assert r.status_code == 200
    assert "Irish Potato" in r.text
    assert "Maize" in r.text


def test_price_returns_end():
    r = _post("1*1")
    assert r.status_code == 200
    assert r.text.startswith("END")
    assert "45,000" in r.text


def test_weather():
    r = _post("2")
    assert r.status_code == 200
    assert r.text.startswith("END Weather - ")
    assert "Jos:" in r.text


def test_registration():
    phone = "+2348000000123"
    r1 = _post("3", phone=phone)
    assert r1.text.startswith("CON")
    assert "Hausa" in r1.text

    r2 = _post("3*2", phone=phone)
    assert r2.text.startswith("END Registered (Hausa)")


def test_admin_auth_and_price_update():
    r_bad = client.get("/admin/prices", headers={"X-Admin-Token": "wrong"})
    assert r_bad.status_code == 401

    r_add = client.post(
        "/admin/prices",
        headers={"X-Admin-Token": "test-token"},
        json={
            "commodity_slug": "irish-potato",
            "market": "Jos Market",
            "price_ngn": 52000,
            "source": "test",
        },
    )
    assert r_add.status_code == 200
    assert r_add.json()["ok"] is True

    r_ussd = _post("1*1")
    assert "52,000" in r_ussd.text


def test_ivr_english_flow():
    phone = "+2348000000201"

    r0 = client.post("/ivr?stage=start", data={"callerNumber": phone, "sessionState": "new"})
    assert r0.status_code == 200
    assert "Press 1 for English" in r0.text

    r1 = client.post("/ivr?stage=lang", data={"callerNumber": phone, "sessionState": "active", "dtmfDigits": "1"})
    assert "Press 1 for market prices" in r1.text

    r2 = client.post("/ivr?stage=main", data={"callerNumber": phone, "sessionState": "active", "dtmfDigits": "1"})
    assert "Press 1 for Irish Potato" in r2.text
    assert "Press 2 for Maize" in r2.text

    r3 = client.post("/ivr?stage=market", data={"callerNumber": phone, "sessionState": "active", "dtmfDigits": "2"})
    assert "Maize" in r3.text
    assert "32,000" in r3.text


def test_ivr_hausa_register_and_sms_log():
    phone = "+2348000000202"

    client.post("/ivr?stage=start", data={"callerNumber": phone, "sessionState": "new"})
    r1 = client.post("/ivr?stage=lang", data={"callerNumber": phone, "sessionState": "active", "dtmfDigits": "2"})
    assert "Danna 1 don farashin kaya" in r1.text

    r2 = client.post("/ivr?stage=main", data={"callerNumber": phone, "sessionState": "active", "dtmfDigits": "3"})
    assert "Rajista ya yi nasara" in r2.text

    with Session(engine) as s:
        user = s.exec(select(User).where(User.phone == phone)).first()
        assert user is not None
        assert user.registered is True
        assert user.language == "ha"
        logs = s.exec(select(SMSLog).where(SMSLog.phone == phone)).all()
        assert any(l.direction == "out" and l.language == "ha" for l in logs)


def test_sms_inbound_price_and_logs():
    phone = "+2348000000203"
    r = client.post(
        "/sms/inbound",
        data={"from": phone, "to": "1234", "text": "PRICE maize"},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert "Maize" in data["reply"]
    assert "32,000" in data["reply"]

    logs_resp = client.get("/sms/logs", headers={"X-Admin-Token": "test-token"})
    assert logs_resp.status_code == 200
    logs = logs_resp.json()
    assert len(logs) >= 2


def test_admin_stats():
    r = client.get("/admin/stats", headers={"X-Admin-Token": "test-token"})
    assert r.status_code == 200
    data = r.json()
    assert "users_total" in data
    assert "commodities_active" in data
    assert "sms_total" in data
    assert data["users_total"] >= 1


def test_admin_add_and_toggle_commodity():
    r_add = client.post(
        "/admin/commodities",
        headers={"X-Admin-Token": "test-token"},
        json={
            "slug": "pepper",
            "name_en": "Pepper",
            "name_local": "Barkono",
            "unit": "bag",
            "active": True,
        },
    )
    assert r_add.status_code == 200
    cid = r_add.json()["id"]

    r_patch = client.patch(
        f"/admin/commodities/{cid}",
        headers={"X-Admin-Token": "test-token"},
        json={"active": False},
    )
    assert r_patch.status_code == 200
    assert r_patch.json()["active"] is False


def test_admin_broadcast_sms():
    r = client.post(
        "/admin/broadcast",
        headers={"X-Admin-Token": "test-token"},
        json={
            "message": "PRB Alert: Market opens at 8am tomorrow.",
            "language": "ha",
            "registered_only": True,
        },
    )
    assert r.status_code == 200
    data = r.json()
    assert data["ok"] is True
    assert data["queued_sms"] >= 1
    assert data["language_filter"] == "ha"

    logs = client.get("/sms/logs", headers={"X-Admin-Token": "test-token"}).json()
    assert any("Market opens" in l["body"] for l in logs)


def test_admin_analytics():
    r = client.get("/admin/analytics", headers={"X-Admin-Token": "test-token"})
    assert r.status_code == 200
    data = r.json()
    assert "total_events" in data
    assert "by_channel" in data
    assert "by_action" in data
    assert "by_outcome" in data
    assert "recent" in data
    assert data["total_events"] > 0
    assert data["by_channel"].get("ussd", 0) >= 1
    assert data["by_channel"].get("ivr", 0) >= 1
    assert data["by_channel"].get("sms", 0) >= 1


def test_admin_analytics_unauthorized():
    r = client.get("/admin/analytics", headers={"X-Admin-Token": "wrong"})
    assert r.status_code == 401


def test_weather_hausa_and_cache():
    phone = "+2348000000777"
    _post("3*2", phone=phone)  # register in Hausa

    r = _post("2", phone=phone)
    assert r.status_code == 200
    assert r.text.startswith("END Yanayi - ")
    assert "Jos:" in r.text
    assert _WEATHER_CACHE["ts"] > 0
    assert _WEATHER_CACHE["ha"] != ""
    assert _WEATHER_CACHE["en"] != ""


def test_sms_registration_en_and_ha():
    phone_ha = "+2348000000888"
    r_ha = client.post(
        "/sms/inbound",
        data={"from": phone_ha, "to": "1234", "text": "REGISTER HA"},
    )
    assert r_ha.status_code == 200
    assert "Rajista" in r_ha.json()["reply"]

    phone_en = "+2348000000889"
    r_en = client.post(
        "/sms/inbound",
        data={"from": phone_en, "to": "1234", "text": "REGISTER EN"},
    )
    assert r_en.status_code == 200
    assert "Registration successful" in r_en.json()["reply"]

    with Session(engine) as s:
        u_ha = s.exec(select(User).where(User.phone == phone_ha)).first()
        u_en = s.exec(select(User).where(User.phone == phone_en)).first()
        assert u_ha is not None and u_ha.registered is True and u_ha.language == "ha"
        assert u_en is not None and u_en.registered is True and u_en.language == "en"


def test_sms_weather_query():
    phone = "+2348000000890"
    r = client.post(
        "/sms/inbound",
        data={"from": phone, "to": "1234", "text": "WEATHER"},
    )
    assert r.status_code == 200
    reply = r.json()["reply"]
    assert "Weather - " in reply or "Yanayi - " in reply
    assert "Jos:" in reply