"""Initialize a SQLite development database; production uses db/migrate.py."""

from sqlalchemy import inspect, select, text

from .db import Base, SessionLocal, engine
from .models import SchemaVersion, Staff


def initialize():
    if engine.dialect.name != "sqlite":
        raise RuntimeError("Local initialization is restricted to SQLite. Use db/migrate.py for Azure SQL.")
    Base.metadata.create_all(engine)
    if "demo_dataset" not in {column["name"] for column in inspect(engine).get_columns("sites")}:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE sites ADD COLUMN demo_dataset VARCHAR(80)"))
    with engine.begin() as connection:
        connection.execute(text("CREATE INDEX IF NOT EXISTS ix_sites_demo_dataset ON sites(demo_dataset)"))
        connection.execute(
            text(
                "CREATE UNIQUE INDEX IF NOT EXISTS ux_sites_demo_name ON sites(demo_dataset, name) "
                "WHERE demo_dataset IS NOT NULL"
            )
        )
    with SessionLocal() as db:
        version = db.scalar(select(SchemaVersion))
        if version:
            version.version = 2
        else:
            db.add(SchemaVersion(version=2))
        if not db.scalar(select(Staff).where(Staff.email == "myaacoub@microsoft.com")):
            db.add(Staff(name="Michael Yaacoub", email="myaacoub@microsoft.com", role="admin"))
        db.commit()
    print("SQLite database initialized")


if __name__ == "__main__":
    initialize()
