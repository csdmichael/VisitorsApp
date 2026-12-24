"""Initialize a SQLite development database; production uses db/migrate.py."""

from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import SchemaVersion, Staff


def initialize():
    if engine.dialect.name != "sqlite":
        raise RuntimeError("Local initialization is restricted to SQLite. Use db/migrate.py for Azure SQL.")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if not db.get(SchemaVersion, 1):
            db.add(SchemaVersion(version=1))
        if not db.scalar(select(Staff).where(Staff.email == "myaacoub@microsoft.com")):
            db.add(Staff(name="Michael Yaacoub", email="myaacoub@microsoft.com", role="admin"))
        db.commit()
    print("SQLite database initialized")


if __name__ == "__main__":
    initialize()
