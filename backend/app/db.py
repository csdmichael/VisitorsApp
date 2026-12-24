import struct

from azure.identity import DefaultAzureCredential
from sqlalchemy import create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from .config import settings


class Base(DeclarativeBase):
    pass


config = settings()
if config.sql_server:
    url = URL.create(
        "mssql+pyodbc",
        query={
            "odbc_connect": (
                f"Driver={{ODBC Driver 18 for SQL Server}};"
                f"Server=tcp:{config.sql_server},1433;Database={config.sql_database};"
                "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;"
            )
        },
    )
    engine = create_engine(url, pool_pre_ping=True, hide_parameters=True)
    credential = DefaultAzureCredential()

    @event.listens_for(engine, "do_connect")
    def provide_token(dialect, conn_rec, cargs, cparams):
        cargs[0] = cargs[0].replace(";Trusted_Connection=Yes", "")
        token = credential.get_token("https://database.windows.net/.default").token
        encoded = token.encode("utf-16-le")
        cparams["attrs_before"] = {1256: struct.pack(f"<I{len(encoded)}s", len(encoded), encoded)}

else:
    engine = create_engine(
        config.database_url,
        connect_args={"check_same_thread": False} if config.database_url.startswith("sqlite") else {},
        pool_pre_ping=True,
        hide_parameters=True,
    )
    if config.database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def enable_foreign_keys(connection, record):
            connection.execute("PRAGMA foreign_keys=ON")


SessionLocal = sessionmaker(bind=engine, expire_on_commit=False)


def get_db():
    with SessionLocal() as db:
        yield db
