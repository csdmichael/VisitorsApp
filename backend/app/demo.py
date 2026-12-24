import json
import logging
import secrets
from datetime import date, datetime, timezone
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import admin
from .db import get_db
from .models import CheckinSession, Event, Site, SiteManager, SiteSchedule, Staff, Visit, Visitor
from .schemas import ScheduleInput, SiteInput, VisitorInput

router = APIRouter(prefix="/api/demo", tags=["demo data"])
logger = logging.getLogger(__name__)
DATASET_ID = "ca-food-demo-v1"
PREFIX = "[DEMO CA] "
DATA_FILE = Path(__file__).resolve().parent.parent / "sample_data" / "dataset.json"


class ClearDemoInput(BaseModel):
    confirmation: str = Field(pattern=r"^CLEAR DEMO DATA$")


def dataset():
    try:
        content = json.loads(DATA_FILE.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        logger.exception("Demo dataset could not be loaded")
        raise HTTPException(503, "The demo dataset is not available on this deployment") from None
    if content.get("dataset_id") != DATASET_ID:
        logger.error("Unexpected demo dataset identifier")
        raise HTTPException(503, "The demo dataset identifier is invalid")
    return content


def demo_site_ids(db: Session):
    return select(Site.id).where(Site.demo_dataset == DATASET_ID)


@router.get("")
def status(db: Session = Depends(get_db), user: Staff = Depends(admin)):
    data = dataset()
    ids = demo_site_ids(db)
    events = select(Event.id).where(Event.site_id.in_(ids))
    sessions = select(CheckinSession.id).where(CheckinSession.site_id.in_(ids))
    return {
        "dataset_id": DATASET_ID,
        "start": data["start"],
        "end": data["end"],
        "sites": db.scalar(select(func.count()).select_from(Site).where(Site.id.in_(ids))),
        "visitors": db.scalar(select(func.count()).select_from(Visitor).where(Visitor.event_id.in_(events))),
        "visits": db.scalar(select(func.count()).select_from(Visit).where(Visit.session_id.in_(sessions))),
        "available_sites": len(data["sites"]),
        "available_visitors": len(data["visitors"]),
        "available_visits": len(data["visits"]),
    }


@router.post("/load")
def load(db: Session = Depends(get_db), user: Staff = Depends(admin)):
    data = dataset()
    if db.scalar(select(Site.id).where(Site.demo_dataset == DATASET_ID)):
        raise HTTPException(409, "Demo data is already loaded. Clear it before loading a fresh copy.")
    site_ids, event_ids, visitor_ids, session_ids = {}, {}, {}, {}
    # The bundle is repository-owned, not an arbitrary JSON or SQL upload.
    try:
        for source in data["sites"]:
            fields = SiteInput.model_validate(source).model_dump()
            fields["name"] = PREFIX + fields["name"]
            site = Site(**fields, demo_dataset=DATASET_ID)
            db.add(site)
            db.flush()
            site_ids[source["key"]] = site.id
            event = Event(site_id=site.id, name=site.name)
            db.add(event)
            db.flush()
            event_ids[source["key"]] = event.id
            db.add_all(
                [
                    SiteSchedule(site_id=site.id, **ScheduleInput.model_validate(s).model_dump())
                    for s in source["schedules"]
                ]
            )
        for source in data["visitors"]:
            visitor = Visitor(
                event_id=event_ids[source["site_key"]], **VisitorInput.model_validate(source).model_dump(mode="json")
            )
            db.add(visitor)
            db.flush()
            visitor_ids[source["key"]] = visitor.id
        for source in data["sessions"]:
            session = CheckinSession(
                site_id=site_ids[source["site_key"]],
                day=date.fromisoformat(source["day"]),
                token=secrets.token_urlsafe(32),
                active=False,
            )
            db.add(session)
            db.flush()
            session_ids[source["key"]] = session.id
        db.add_all(
            [
                Visit(
                    visitor_id=visitor_ids[source["visitor_key"]],
                    session_id=session_ids[source["session_key"]],
                    timestamp=datetime.fromisoformat(source["timestamp"].replace("Z", "+00:00"))
                    .astimezone(timezone.utc)
                    .replace(tzinfo=None),
                )
                for source in data["visits"]
            ]
        )
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Demo data changed concurrently. Refresh and try again.") from None
    except (KeyError, ValueError, TypeError):
        db.rollback()
        logger.exception("Demo dataset validation failed")
        raise HTTPException(503, "The demo dataset is invalid; regenerate it before loading") from None
    return {"message": "Synthetic demo data loaded", **status(db, user)}


@router.post("/clear")
def clear(body: ClearDemoInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    ids = list(db.scalars(demo_site_ids(db)))
    if not ids:
        return {"message": "No demo data is loaded", "sites_removed": 0}
    events = list(db.scalars(select(Event.id).where(Event.site_id.in_(ids))))
    sessions = list(db.scalars(select(CheckinSession.id).where(CheckinSession.site_id.in_(ids))))
    visitors = list(db.scalars(select(Visitor.id).where(Visitor.event_id.in_(events))))
    db.execute(delete(Visit).where(Visit.session_id.in_(sessions)))
    db.execute(delete(Visit).where(Visit.visitor_id.in_(visitors)))
    db.execute(delete(CheckinSession).where(CheckinSession.site_id.in_(ids)))
    db.execute(delete(Visitor).where(Visitor.event_id.in_(events)))
    db.execute(delete(SiteSchedule).where(SiteSchedule.site_id.in_(ids)))
    db.execute(delete(SiteManager).where(SiteManager.site_id.in_(ids)))
    db.execute(delete(Event).where(Event.site_id.in_(ids)))
    db.execute(delete(Site).where(Site.id.in_(ids), Site.demo_dataset == DATASET_ID))
    db.commit()
    return {"message": "Demo data cleared; non-demo data and staff retained", "sites_removed": len(ids)}
