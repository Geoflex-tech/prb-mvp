from sqlmodel import Session
from .models import ChannelEvent


def log_event(
    session: Session,
    channel: str,
    phone: str,
    action: str,
    outcome: str = "ok",
    language: str = "en",
) -> ChannelEvent:
    ev = ChannelEvent(
        channel=channel,
        phone=phone,
        action=action,
        outcome=outcome,
        language=language,
    )
    session.add(ev)
    session.commit()
    session.refresh(ev)
    return ev