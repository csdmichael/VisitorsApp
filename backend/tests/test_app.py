import re
from datetime import datetime, timedelta, timezone
from io import BytesIO
from zoneinfo import ZoneInfo

import pytest
from fastapi.testclient import TestClient
from openpyxl import Workbook, load_workbook
from sqlalchemy import create_engine, event, select
from sqlalchemy.dialects import mssql
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import main
from app.auth import digest, utc_now
from app.config import settings
from app.db import Base, get_db
from app.models import CheckinSession, LoginSession, SchemaVersion, SiteManager, Staff, Visit


@pytest.fixture
def setup(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    with factory() as db:
        db.add_all(
            [
                SchemaVersion(version=2),
                Staff(id=1, name="Admin", email="admin@example.com", role="admin"),
                Staff(id=2, name="Manager", email="manager@example.com", role="manager"),
                LoginSession(digest=digest("admin-token"), staff_id=1, expires_at=utc_now() + timedelta(hours=1)),
                LoginSession(digest=digest("manager-token"), staff_id=2, expires_at=utc_now() + timedelta(hours=1)),
            ]
        )
        db.commit()

    def db_dependency():
        with factory() as db:
            yield db

    monkeypatch.setattr(main, "SessionLocal", factory)
    monkeypatch.setattr(settings(), "testing", True)
    monkeypatch.setattr(settings(), "cookie_secure", False)
    monkeypatch.setattr(settings(), "public_origin", "http://testserver")
    main.app.dependency_overrides[get_db] = db_dependency
    with TestClient(main.app) as client:
        client.cookies.set("visitor_session", "admin-token")
        yield client, factory
    main.app.dependency_overrides.clear()
    engine.dispose()


def site(client, name="Community Center"):
    response = client.post("/api/sites", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def visitor(client, site_id, name="Alex Visitor"):
    response = client.post(f"/api/sites/{site_id}/visitors", json={"name": name})
    assert response.status_code == 201, response.text
    return response.json()["id"]


def workbook_bytes(rows):
    workbook = Workbook()
    for row in rows:
        workbook.active.append(row)
    output = BytesIO()
    workbook.save(output)
    return output.getvalue()


@pytest.fixture
def sql_server_queries(setup):
    _, factory = setup
    engine = factory.kw["bind"]

    def validate(connection, statement, multiparams, params, execution_options):
        sql = str(statement.compile(dialect=mssql.dialect()))
        assert not re.search(r"\bIS (?:0|1)\b", sql), sql
        assert not re.search(r"(?:SELECT|,)\s+EXISTS\s*\(", sql), sql

    event.listen(engine, "before_execute", validate)
    yield
    event.remove(engine, "before_execute", validate)


@pytest.mark.usefixtures("sql_server_queries")
def test_role_scope_and_reporting(setup):
    client, factory = setup
    first, second = site(client), site(client, "Other Site")
    visitor(client, first)
    with factory() as db:
        db.add(SiteManager(site_id=first, manager_id=2))
        db.commit()
    client.cookies.set("visitor_session", "manager-token")
    assert [s["id"] for s in client.get("/api/sites").json()] == [first]
    assert client.post("/api/sites", json={"name": "Not allowed"}).status_code == 403
    assert client.get("/api/staff").status_code == 403
    assert client.get(f"/api/sites/{second}/visitors").status_code == 403
    today = datetime.now(timezone.utc).date().isoformat()
    report = client.get(f"/api/reports?start={today}&end={today}").json()
    assert [s["site_id"] for s in report["sites"]] == [first]
    assert client.get(f"/api/reports?start={today}&end={today}&site_id={second}").status_code == 403
    assert client.put(f"/api/sites/{first}/managers", json={"manager_ids": []}).status_code == 403


@pytest.mark.usefixtures("sql_server_queries")
def test_public_checkin_duplicate_and_next_day(setup):
    client, factory = setup
    first = site(client)
    visitor_id = visitor(client, first)
    wrong_visitor = visitor(client, site(client, "Other"), "Other Person")
    session = client.post(f"/api/sites/{first}/sessions").json()
    client.cookies.clear()
    assert client.get("/api/sites").status_code == 401
    token = session["token"]
    assert client.get(f"/api/kiosk/{token}/visitors?q=Alex").json() == [
        {"id": visitor_id, "name": "Alex Visitor", "checked_in": False}
    ]
    assert client.post(f"/api/kiosk/{token}/checkin", json={"visitor_id": wrong_visitor}).status_code == 404
    result = client.post(f"/api/kiosk/{token}/checkin", json={"visitor_id": visitor_id})
    assert result.json() == {"message": "Checked in successfully", "visited": 1, "registered": 1}
    assert client.post(f"/api/kiosk/{token}/checkin", json={"visitor_id": visitor_id}).status_code == 409
    assert client.get(f"/api/kiosk/{token}/visitors?q=Alex").json()[0]["checked_in"] is True
    with factory() as db:
        old = db.get(CheckinSession, session["id"])
        old.day -= timedelta(days=1)
        db.commit()
    assert client.post(f"/api/kiosk/{token}/checkin", json={"visitor_id": visitor_id}).status_code == 410
    client.cookies.set("visitor_session", "admin-token")
    new = client.post(f"/api/sites/{first}/sessions").json()
    assert new["id"] != session["id"]
    assert client.post(f"/api/kiosk/{new['token']}/checkin", json={"visitor_id": visitor_id}).status_code == 200
    with factory() as db:
        assert len(db.scalars(select(Visit)).all()) == 2


def test_session_close_reopen_preserves_duplicate_constraint(setup):
    client, _ = setup
    first = site(client)
    visitor_id = visitor(client, first)
    session = client.post(f"/api/sites/{first}/sessions").json()
    assert client.post(f"/api/kiosk/{session['token']}/checkin", json={"visitor_id": visitor_id}).status_code == 200
    assert client.post(f"/api/sessions/{session['id']}/close").status_code == 200
    assert client.get(f"/api/kiosk/{session['token']}").json()["active"] is False
    assert client.get(f"/api/kiosk/{session['token']}/visitors?q=Alex").status_code == 410
    reopened = client.post(f"/api/sites/{first}/sessions").json()
    assert reopened["id"] == session["id"]
    assert reopened["token"] != session["token"]
    assert client.get(f"/api/kiosk/{session['token']}").status_code == 404
    assert client.post(f"/api/kiosk/{reopened['token']}/checkin", json={"visitor_id": visitor_id}).status_code == 409


def test_schedule_and_validation(setup):
    client, _ = setup
    first = site(client)
    assert client.post("/api/sites", json={"name": " ", "time_zone": "invalid"}).status_code == 422
    today = datetime.now(ZoneInfo("America/Los_Angeles")).weekday()
    assert (
        client.put(
            f"/api/sites/{first}/schedules",
            json={"schedules": [{"day_of_week": today, "start_at": "12:00", "end_at": "11:00"}]},
        ).status_code
        == 422
    )
    assert (
        client.put(
            f"/api/sites/{first}/schedules",
            json={"schedules": [{"day_of_week": (today + 1) % 7, "start_at": "00:00", "end_at": "23:59"}]},
        ).status_code
        == 200
    )
    assert client.post(f"/api/sites/{first}/sessions").status_code == 409


def test_excel_template_import_atomic_validation(setup):
    client, _ = setup
    first = site(client)
    template = client.get(f"/api/sites/{first}/visitors/template")
    assert template.status_code == 200
    assert list(load_workbook(BytesIO(template.content)).active.values) == [("Name", "Email")]
    invalid = workbook_bytes([["Name", "Email"], ["Valid", ""], ["Invalid", "not-an-email"]])
    response = client.post(
        f"/api/sites/{first}/visitors/import", files={"file": ("visitors.xlsx", invalid, "application/octet-stream")}
    )
    assert response.status_code == 422
    assert client.get(f"/api/sites/{first}/visitors").json() == []
    valid = workbook_bytes([["Name", "Email"], ["Sam", None], ["Taylor", "taylor@example.com"]])
    response = client.post(f"/api/sites/{first}/visitors/import", files={"file": ("visitors.xlsx", valid)})
    assert response.json() == {"imported": 2}
    assert len(client.get(f"/api/sites/{first}/visitors").json()) == 2
    manual = client.post(f"/api/sites/{first}/visitors", json={"name": "No Email", "email": ""})
    assert manual.status_code == 201
    assert manual.json()["email"] is None
    assert (
        client.post(f"/api/sites/{first}/visitors/import", files={"file": ("bad.xlsx", b"broken")}).status_code == 422
    )
    formulas = workbook_bytes([["Name", "Email"], ["=1+1", None]])
    assert (
        client.post(f"/api/sites/{first}/visitors/import", files={"file": ("formulas.xlsx", formulas)}).status_code
        == 422
    )


def test_soft_delete_preserves_historical_report(setup):
    client, _ = setup
    first = site(client)
    visitor_id = visitor(client, first)
    session = client.post(f"/api/sites/{first}/sessions").json()
    client.post(f"/api/kiosk/{session['token']}/checkin", json={"visitor_id": visitor_id})
    assert client.delete(f"/api/visitors/{visitor_id}").status_code == 200
    assert client.delete(f"/api/sites/{first}").status_code == 200
    assert client.get("/api/sites").json() == []
    today = datetime.now(timezone.utc).date().isoformat()
    report = client.get(f"/api/reports?start={today}&end={today}").json()
    assert report["total_visits"] == 1
    assert report["visits"][0]["visitor_name"] == "Alex Visitor"
    assert report["sites"][0]["registered"] == 0
    assert client.get(f"/api/kiosk/{session['token']}").json()["active"] is False
    assert client.get("/api/reports?start=2026-12-31&end=2026-01-01").status_code == 422


@pytest.mark.usefixtures("sql_server_queries")
def test_otp_single_use_and_cookie_security(setup, monkeypatch):
    client, _ = setup
    client.cookies.clear()
    monkeypatch.setattr("app.auth.secrets.randbelow", lambda upper: 123456)
    assert client.post("/api/auth/request", json={"email": "ADMIN@example.com"}).status_code == 200
    assert client.post("/api/auth/request", json={"email": "admin@example.com"}).status_code == 429
    assert client.post("/api/auth/verify", json={"email": "admin@example.com", "code": "000000"}).status_code == 401
    response = client.post("/api/auth/verify", json={"email": "admin@example.com", "code": "123456"})
    assert response.status_code == 200, response.text
    assert "HttpOnly" in response.headers["set-cookie"]
    assert "SameSite=strict" in response.headers["set-cookie"]
    assert client.get("/api/auth/me").json()["role"] == "admin"
    assert client.post("/api/auth/verify", json={"email": "admin@example.com", "code": "123456"}).status_code == 401
    assert client.post("/api/auth/logout").status_code == 200
    assert client.get("/api/auth/me").status_code == 401


def test_otp_attempt_limit_and_unknown_user(setup, monkeypatch):
    client, _ = setup
    monkeypatch.setattr("app.auth.secrets.randbelow", lambda upper: 123456)
    assert client.post("/api/auth/request", json={"email": "nobody@example.com"}).status_code == 200
    client.post("/api/auth/request", json={"email": "admin@example.com"})
    for _ in range(5):
        assert client.post("/api/auth/verify", json={"email": "admin@example.com", "code": "000000"}).status_code == 401
    assert client.post("/api/auth/verify", json={"email": "admin@example.com", "code": "123456"}).status_code == 401


def test_inactive_account_and_csrf(setup):
    client, factory = setup
    assert (
        client.post("/api/sites", json={"name": "CSRF"}, headers={"origin": "https://evil.example"}).status_code == 403
    )
    assert (
        client.put(
            "/api/staff/1",
            json={
                "name": "Admin",
                "email": "admin@example.com",
                "role": "manager",
                "is_active": True,
            },
        ).status_code
        == 409
    )
    with factory() as db:
        db.get(Staff, 2).is_active = False
        db.commit()
    client.cookies.set("visitor_session", "manager-token")
    assert client.get("/api/auth/me").status_code == 401


def test_demo_load_reporting_and_clear_preserves_untagged_data(setup):
    client, factory = setup
    real_site = site(client, "[DEMO CA] User-created site without a demo attribute")
    real_visitor = visitor(client, real_site, "Real Record")
    session = client.post(f"/api/sites/{real_site}/sessions").json()
    assert client.post(f"/api/kiosk/{session['token']}/checkin", json={"visitor_id": real_visitor}).status_code == 200
    loaded = client.post("/api/demo/load")
    assert loaded.status_code == 200, loaded.text
    data = loaded.json()
    with factory() as db:
        real_visit = db.scalar(select(Visit).where(Visit.visitor_id == real_visitor))
        assert real_visit is not None
        real_visit.timestamp = datetime.fromisoformat(data["end"])
        db.commit()
    assert data["sites"] == 10
    assert data["visitors"] == 400
    assert data["visits"] == data["available_visits"]
    assert data["visits"] > 1000
    assert client.post("/api/demo/load").status_code == 409
    tagged = [s for s in client.get("/api/sites").json() if s["demo_dataset"]]
    assert len(tagged) == 10
    assert all(s["name"].startswith("[DEMO CA] ") and s["state"] == "CA" for s in tagged)
    report = client.get(f"/api/reports?start={data['start']}&end={data['end']}").json()
    assert report["total_visits"] == data["visits"] + 1
    assert len(report["visits"]) == 1000
    assert sum(s["visits"] for s in report["sites"]) == data["visits"] + 1
    with factory() as db:
        from app.models import Site

        db.get(Site, tagged[0]["id"]).name = "Renamed demo site"
        db.commit()
    assert client.post("/api/demo/clear", json={"confirmation": "yes"}).status_code == 422
    assert client.post("/api/demo/clear", json={"confirmation": "CLEAR DEMO DATA"}).json()["sites_removed"] == 10
    assert client.get("/api/demo").json()["sites"] == 0
    assert [s["id"] for s in client.get("/api/sites").json()] == [real_site]
    assert client.get(f"/api/sites/{real_site}/visitors").json()[0]["id"] == real_visitor
    with factory() as db:
        assert len(db.scalars(select(Visit)).all()) == 1
        assert len(db.scalars(select(Staff)).all()) == 2
    assert client.post("/api/demo/clear", json={"confirmation": "CLEAR DEMO DATA"}).json()["sites_removed"] == 0
    assert client.post("/api/demo/load").status_code == 200


def test_demo_controls_are_admin_only(setup):
    client, _ = setup
    client.cookies.set("visitor_session", "manager-token")
    assert client.get("/api/demo").status_code == 403
    assert client.post("/api/demo/load").status_code == 403
    assert client.post("/api/demo/clear", json={"confirmation": "CLEAR DEMO DATA"}).status_code == 403
    client.cookies.clear()
    assert client.post("/api/demo/load").status_code == 401


def test_sample_attendance_matches_sourced_schedule_and_has_no_duplicate_visits():
    from app.demo import dataset

    data = dataset()
    sites = {s["key"]: s for s in data["sites"]}
    sessions = {s["key"]: s for s in data["sessions"]}
    visitors = {v["key"]: v for v in data["visitors"]}
    seen = set()
    assert len(sites) == 10
    assert all(s["source_url"].startswith("https://") for s in sites.values())
    for visit in data["visits"]:
        key = (visit["visitor_key"], visit["session_key"])
        assert key not in seen
        seen.add(key)
        session = sessions[visit["session_key"]]
        assert visitors[visit["visitor_key"]]["site_key"] == session["site_key"]
        source = sites[session["site_key"]]
        timestamp = datetime.fromisoformat(visit["timestamp"]).astimezone(ZoneInfo(source["time_zone"]))
        assert timestamp.date().isoformat() == session["day"]
        schedule = next(s for s in source["schedules"] if s["day_of_week"] == timestamp.weekday())
        assert schedule["start_at"] <= timestamp.strftime("%H:%M") < schedule["end_at"]
        assert not any(c["start"] <= session["day"] <= c["end"] for c in source.get("closures", []))
