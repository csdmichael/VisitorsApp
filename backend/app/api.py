import secrets
from collections import Counter, defaultdict
from datetime import date, datetime, time, timedelta, timezone
from io import BytesIO
from zipfile import BadZipFile, ZipFile
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Depends, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from pydantic import ValidationError
from sqlalchemy import case, delete, false, func, select, true
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from .auth import admin, current_user, utc_now
from .db import get_db
from .models import CheckinSession, Event, Site, SiteManager, SiteSchedule, Staff, Visit, Visitor
from .schemas import (
    CheckinInput,
    ManagersInput,
    SchedulesInput,
    SiteInput,
    StaffInput,
    StaffOutput,
    VisitorInput,
)

router = APIRouter(prefix="/api")


def accessible_site(site_id: int, db: Session, user: Staff, include_deleted: bool = False) -> Site:
    site = db.get(Site, site_id)
    if not site or (not site.is_active and not include_deleted):
        raise HTTPException(404, "Site not found")
    if user.role != "admin" and not db.get(SiteManager, (site_id, user.id)):
        raise HTTPException(403, "You do not manage this site")
    return site


def event_for(site_id: int, db: Session) -> Event:
    event = db.scalar(select(Event).where(Event.site_id == site_id))
    if not event:
        raise HTTPException(409, "Site event is missing")
    return event


def visitor_for(visitor_id: int, db: Session, user: Staff) -> Visitor:
    visitor = db.get(Visitor, visitor_id)
    if not visitor or not visitor.is_active:
        raise HTTPException(404, "Visitor not found")
    event = db.get(Event, visitor.event_id)
    accessible_site(event.site_id, db, user)
    return visitor


@router.get("/sites")
def sites(db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    query = select(Site).where(Site.is_active == true())
    if user.role != "admin":
        query = query.join(SiteManager).where(SiteManager.manager_id == user.id)
    return db.scalars(query.order_by(Site.name)).all()


@router.post("/sites", status_code=201)
def create_site(body: SiteInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    site = Site(**body.model_dump())
    db.add(site)
    db.flush()
    db.add(Event(site_id=site.id, name=site.name))
    db.commit()
    return site


@router.put("/sites/{site_id}")
def edit_site(site_id: int, body: SiteInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    site = accessible_site(site_id, db, user)
    for key, value in body.model_dump().items():
        setattr(site, key, value)
    event_for(site_id, db).name = site.name
    db.commit()
    return site


@router.delete("/sites/{site_id}")
def remove_site(site_id: int, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    site = accessible_site(site_id, db, user)
    site.is_active = False
    for session in db.scalars(select(CheckinSession).where(CheckinSession.site_id == site_id)):
        session.active = False
    db.commit()
    return {"message": "Site archived; historical visits retained"}


@router.get("/staff", response_model=list[StaffOutput])
def staff(db: Session = Depends(get_db), user: Staff = Depends(admin)):
    return db.scalars(select(Staff).order_by(Staff.name)).all()


@router.post("/staff", response_model=StaffOutput, status_code=201)
def create_staff(body: StaffInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    record = Staff(**(body.model_dump() | {"email": str(body.email).lower()}))
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already exists with that email") from None
    return record


@router.put("/staff/{staff_id}", response_model=StaffOutput)
def edit_staff(staff_id: int, body: StaffInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    record = db.get(Staff, staff_id)
    if not record:
        raise HTTPException(404, "Account not found")
    if staff_id == user.id and (not body.is_active or body.role != "admin"):
        raise HTTPException(409, "You cannot deactivate or demote your own account")
    for key, value in (body.model_dump() | {"email": str(body.email).lower()}).items():
        setattr(record, key, value)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "An account already exists with that email") from None
    return record


@router.get("/sites/{site_id}/managers", response_model=list[StaffOutput])
def managers(site_id: int, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    accessible_site(site_id, db, user)
    return db.scalars(select(Staff).join(SiteManager).where(SiteManager.site_id == site_id)).all()


@router.put("/sites/{site_id}/managers")
def assign_managers(site_id: int, body: ManagersInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    accessible_site(site_id, db, user)
    ids = set(body.manager_ids)
    valid = set(
        db.scalars(
            select(Staff.id).where(
                Staff.id.in_(ids),
                Staff.role == "manager",
                Staff.is_active == true(),
            )
        )
    )
    if ids != valid:
        raise HTTPException(422, "Assignments must reference active site managers")
    db.execute(delete(SiteManager).where(SiteManager.site_id == site_id))
    db.add_all([SiteManager(site_id=site_id, manager_id=i) for i in ids])
    db.commit()
    return {"message": "Managers assigned"}


@router.get("/sites/{site_id}/schedules")
def schedules(site_id: int, db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    accessible_site(site_id, db, user)
    return db.scalars(
        select(SiteSchedule).where(SiteSchedule.site_id == site_id).order_by(SiteSchedule.day_of_week)
    ).all()


@router.put("/sites/{site_id}/schedules")
def save_schedules(site_id: int, body: SchedulesInput, db: Session = Depends(get_db), user: Staff = Depends(admin)):
    accessible_site(site_id, db, user)
    db.execute(delete(SiteSchedule).where(SiteSchedule.site_id == site_id))
    db.add_all([SiteSchedule(site_id=site_id, **s.model_dump()) for s in body.schedules])
    db.commit()
    return {"message": "Schedule saved"}


@router.get("/sites/{site_id}/visitors")
def visitors(
    site_id: int,
    q: str = Query(default="", max_length=200),
    db: Session = Depends(get_db),
    user: Staff = Depends(current_user),
):
    accessible_site(site_id, db, user)
    query = select(Visitor).where(Visitor.event_id == event_for(site_id, db).id, Visitor.is_active == true())
    if q.strip():
        query = query.where(Visitor.name.contains(q.strip(), autoescape=True))
    return db.scalars(query.order_by(Visitor.name)).all()


@router.post("/sites/{site_id}/visitors", status_code=201)
def create_visitor(
    site_id: int, body: VisitorInput, db: Session = Depends(get_db), user: Staff = Depends(current_user)
):
    accessible_site(site_id, db, user)
    visitor = Visitor(event_id=event_for(site_id, db).id, **body.model_dump(mode="json"))
    db.add(visitor)
    db.commit()
    return visitor


@router.put("/visitors/{visitor_id}")
def edit_visitor(
    visitor_id: int, body: VisitorInput, db: Session = Depends(get_db), user: Staff = Depends(current_user)
):
    visitor = visitor_for(visitor_id, db, user)
    for key, value in body.model_dump(mode="json").items():
        setattr(visitor, key, value)
    db.commit()
    return visitor


@router.delete("/visitors/{visitor_id}")
def remove_visitor(visitor_id: int, db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    visitor_for(visitor_id, db, user).is_active = False
    db.commit()
    return {"message": "Visitor archived; historical visits retained"}


@router.get("/sites/{site_id}/visitors/template")
def visitor_template(site_id: int, db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    accessible_site(site_id, db, user)
    workbook = Workbook()
    workbook.active.append(["Name", "Email"])
    workbook.active.column_dimensions["A"].width = 35
    workbook.active.column_dimensions["B"].width = 45
    output = BytesIO()
    workbook.save(output)
    output.seek(0)
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="visitors-template.xlsx"'},
    )


@router.post("/sites/{site_id}/visitors/import")
async def import_visitors(
    site_id: int, file: UploadFile, db: Session = Depends(get_db), user: Staff = Depends(current_user)
):
    accessible_site(site_id, db, user)
    if not file.filename or not file.filename.lower().endswith(".xlsx"):
        raise HTTPException(422, "Upload an .xlsx workbook using the template")
    content = await file.read(5 * 1024 * 1024 + 1)
    if len(content) > 5 * 1024 * 1024:
        raise HTTPException(413, "Workbook must be at most 5 MB")
    try:
        with ZipFile(BytesIO(content)) as archive:
            if sum(entry.file_size for entry in archive.infolist()) > 30 * 1024 * 1024:
                raise HTTPException(413, "Uncompressed workbook is too large")
        workbook = load_workbook(BytesIO(content), read_only=True, data_only=False)
    except (BadZipFile, ValueError, KeyError):
        raise HTTPException(422, "Invalid Excel workbook") from None
    try:
        sheet = workbook.active
        rows = sheet.iter_rows()
        header = next(rows, None)
        if not header or [str(c.value or "").strip() for c in header][:2] != ["Name", "Email"]:
            raise HTTPException(422, "The first two columns must be Name and Email")
        parsed: list[VisitorInput] = []
        for row_number, row in enumerate(rows, 2):
            if row_number > 10001:
                raise HTTPException(422, "Workbook must contain at most 10,000 rows")
            values = [c.value for c in row[:2]]
            if not any(values):
                continue
            if any(c.data_type == "f" for c in row[:2]):
                raise HTTPException(422, f"Row {row_number}: formulas are not allowed")
            try:
                parsed.append(
                    VisitorInput(
                        name=str(values[0] or ""),
                        email=str(values[1]).strip() if len(values) > 1 and values[1] else None,
                    )
                )
            except ValidationError:
                raise HTTPException(422, f"Row {row_number}: a name and valid optional email are required") from None
        if not parsed:
            raise HTTPException(422, "Workbook contains no visitors")
    finally:
        workbook.close()
    event_id = event_for(site_id, db).id
    db.add_all([Visitor(event_id=event_id, **v.model_dump(mode="json")) for v in parsed])
    db.commit()
    return {"imported": len(parsed)}


def local_now(site: Site) -> datetime:
    return datetime.now(timezone.utc).astimezone(ZoneInfo(site.time_zone))


def within_hours(site: Site, db: Session) -> bool:
    now = local_now(site)
    schedule = db.scalars(select(SiteSchedule).where(SiteSchedule.site_id == site.id)).all()
    return not schedule or any(s.day_of_week == now.weekday() and s.start_at <= now.time() < s.end_at for s in schedule)


def session_counts(session: CheckinSession, db: Session) -> dict:
    event_id = event_for(session.site_id, db).id
    registered = db.scalar(
        select(func.count()).select_from(Visitor).where(Visitor.event_id == event_id, Visitor.is_active == true())
    )
    visited = db.scalar(
        select(func.count())
        .select_from(Visit)
        .join(Visitor)
        .where(Visit.session_id == session.id, Visitor.is_active == true())
    )
    return {"visited": visited, "registered": registered}


def session_info(session: CheckinSession, site: Site, db: Session) -> dict:
    active = session.active and site.is_active and session.day == local_now(site).date() and within_hours(site, db)
    return {
        "id": session.id,
        "token": session.token,
        "site_name": site.name,
        "day": session.day,
        "active": active,
        **session_counts(session, db),
    }


@router.post("/sites/{site_id}/sessions")
def activate(site_id: int, db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    site = accessible_site(site_id, db, user)
    if not within_hours(site, db):
        raise HTTPException(409, "This site is outside its scheduled check-in hours")
    day = local_now(site).date()
    session = db.scalar(select(CheckinSession).where(CheckinSession.site_id == site_id, CheckinSession.day == day))
    if session:
        session.active = True
        session.token = secrets.token_urlsafe(32)
    else:
        session = CheckinSession(site_id=site_id, day=day, token=secrets.token_urlsafe(32))
        db.add(session)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Another manager activated this site; please try again") from None
    return session_info(session, site, db)


@router.post("/sessions/{session_id}/close")
def close_session(session_id: int, db: Session = Depends(get_db), user: Staff = Depends(current_user)):
    session = db.get(CheckinSession, session_id)
    if not session:
        raise HTTPException(404, "Session not found")
    accessible_site(session.site_id, db, user)
    session.active = False
    db.commit()
    return {"message": "Check-in session closed"}


def public_session(token: str, db: Session, require_active: bool = True) -> tuple[CheckinSession, Site]:
    session = db.scalar(select(CheckinSession).where(CheckinSession.token == token))
    if not session:
        raise HTTPException(404, "Check-in session not found")
    site = db.get(Site, session.site_id)
    if require_active and not session_info(session, site, db)["active"]:
        raise HTTPException(410, "Check-in is closed. Ask a site manager to activate today's session.")
    return session, site


@router.get("/kiosk/{token}")
def kiosk(token: str, db: Session = Depends(get_db)):
    session, site = public_session(token, db, False)
    info = session_info(session, site, db)
    info.pop("token")
    return info


@router.get("/kiosk/{token}/visitors")
def kiosk_search(token: str, q: str = Query(min_length=2, max_length=200), db: Session = Depends(get_db)):
    session, site = public_session(token, db)
    if len(q.strip()) < 2:
        raise HTTPException(422, "Enter at least two characters")
    checked = select(Visit.id).where(Visit.visitor_id == Visitor.id, Visit.session_id == session.id).exists()
    rows = db.execute(
        select(Visitor.id, Visitor.name, case((checked, true()), else_=false()).label("checked_in"))
        .where(
            Visitor.event_id == event_for(site.id, db).id,
            Visitor.is_active == true(),
            Visitor.name.contains(q.strip(), autoescape=True),
        )
        .order_by(Visitor.name)
        .limit(20)
    )
    return [dict(row._mapping) for row in rows]


@router.post("/kiosk/{token}/checkin")
def checkin(token: str, body: CheckinInput, db: Session = Depends(get_db)):
    session, site = public_session(token, db)
    visitor = db.get(Visitor, body.visitor_id)
    if not visitor or not visitor.is_active or visitor.event_id != event_for(site.id, db).id:
        raise HTTPException(404, "Registered visitor not found at this site")
    db.add(Visit(visitor_id=visitor.id, session_id=session.id, timestamp=utc_now()))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "You have already checked in today") from None
    return {"message": "Checked in successfully", **session_counts(session, db)}


@router.get("/reports")
def reports(
    start: date,
    end: date,
    site_id: int | None = None,
    db: Session = Depends(get_db),
    user: Staff = Depends(current_user),
):
    if end < start or (end - start).days > 366:
        raise HTTPException(422, "Choose an ordered date range of at most 366 days")
    site_query = select(Site)
    if user.role != "admin":
        site_query = site_query.join(SiteManager).where(SiteManager.manager_id == user.id)
    if site_id is not None:
        accessible_site(site_id, db, user, include_deleted=True)
        site_query = site_query.where(Site.id == site_id)
    allowed = db.scalars(site_query.order_by(Site.name)).all()
    ids = [s.id for s in allowed]
    rows = db.execute(
        select(Visit, Visitor, Site)
        .join(Visitor, Visit.visitor_id == Visitor.id)
        .join(CheckinSession, Visit.session_id == CheckinSession.id)
        .join(Site, CheckinSession.site_id == Site.id)
        .where(
            Site.id.in_(ids),
            Visit.timestamp >= datetime.combine(start, time.min),
            Visit.timestamp < datetime.combine(end + timedelta(days=1), time.min),
        )
        .order_by(Visit.timestamp.desc())
    ).all()
    by_site: dict[int, list] = defaultdict(list)
    daily: Counter = Counter()
    for visit, visitor, site in rows:
        by_site[site.id].append((visit, visitor))
        daily[visit.timestamp.date().isoformat()] += 1
    registered = dict(
        db.execute(
            select(Event.site_id, func.count(Visitor.id))
            .join(Visitor, Visitor.event_id == Event.id)
            .where(Event.site_id.in_(ids), Visitor.is_active == true())
            .group_by(Event.site_id)
        ).all()
    )
    return {
        "total_visits": len(rows),
        "unique_visitors": len({v.visitor_id for v, _, _ in rows}),
        "sites": [
            {
                "site_id": s.id,
                "site_name": s.name,
                "visits": len(by_site[s.id]),
                "unique_visitors": len({v.id for _, v in by_site[s.id]}),
                "registered": registered.get(s.id, 0),
            }
            for s in allowed
        ],
        "daily": [
            {"date": (start + timedelta(days=i)).isoformat(), "visits": daily[(start + timedelta(days=i)).isoformat()]}
            for i in range((end - start).days + 1)
        ],
        "visits": [
            {"id": v.id, "timestamp": v.timestamp.isoformat() + "Z", "visitor_name": visitor.name, "site_name": s.name}
            for v, visitor, s in rows[:1000]
        ],
    }
