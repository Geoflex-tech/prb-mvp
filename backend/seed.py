from sqlmodel import Session, select
from app.db import engine, init_db
from app.models import Commodity, Price

init_db()

seed = [
    ("irish-potato", "Irish Potato", "Dankalin Irish", "bag", 45000),
    ("tomato",       "Tomato",       "Tumatir",        "basket", 18000),
    ("maize",        "Maize",        "Masara",         "bag", 32000),
    ("onion",        "Onion",        "Albasa",         "bag", 38000),
]

with Session(engine) as s:
    for slug, en, local, unit, price in seed:
        c = s.exec(select(Commodity).where(Commodity.slug == slug)).first()
        if not c:
            c = Commodity(slug=slug, name_en=en, name_local=local, unit=unit)
            s.add(c)
            s.commit()
            s.refresh(c)
        if not s.exec(select(Price).where(Price.commodity_id == c.id)).first():
            s.add(Price(commodity_id=c.id, market="Jos Market", price_ngn=price))
    s.commit()

print("Seeded commodities and sample prices.")