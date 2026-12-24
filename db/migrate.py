"""Apply ordered SQL Azure migrations independently from UI and API deployment."""

import hashlib
import os
import re
import struct
from pathlib import Path

import pyodbc
from azure.identity import DefaultAzureCredential


def connect(access_token: str | None = None):
    server = os.environ["SQL_SERVER"]
    database = os.environ.get("SQL_DATABASE", "visitors")
    if access_token is None:
        access_token = DefaultAzureCredential().get_token("https://database.windows.net/.default").token
    token = access_token.encode("utf-16-le")
    return pyodbc.connect(
        f"Driver={{ODBC Driver 18 for SQL Server}};Server=tcp:{server},1433;Database={database};"
        "Encrypt=yes;TrustServerCertificate=no;Connection Timeout=30;",
        attrs_before={1256: struct.pack(f"<I{len(token)}s", len(token), token)},
        autocommit=False,
    )


def migrate(access_token: str | None = None):
    with connect(access_token) as connection:
        cursor = connection.cursor()
        cursor.execute("""
            DECLARE @result int;
            EXEC @result = sp_getapplock @Resource='visitors-schema', @LockMode='Exclusive',
                @LockOwner='Transaction', @LockTimeout=60000;
            IF @result < 0 THROW 51000, 'Could not acquire migration lock', 1;
            IF OBJECT_ID('dbo.migrations', 'U') IS NULL
                CREATE TABLE dbo.migrations (
                    name nvarchar(200) NOT NULL PRIMARY KEY,
                    checksum varchar(64) NOT NULL,
                    applied_at datetime2 NOT NULL DEFAULT SYSUTCDATETIME()
                );
        """)
        existing = dict(cursor.execute("SELECT name, checksum FROM dbo.migrations").fetchall())
        for path in sorted((Path(__file__).parent / "migrations").glob("*.sql")):
            content = path.read_text(encoding="utf-8")
            checksum = hashlib.sha256(content.encode()).hexdigest()
            if path.name in existing:
                if existing[path.name] != checksum:
                    raise RuntimeError(f"Applied migration was modified: {path.name}; add a new migration instead")
                print(f"Already applied: {path.name}")
                continue
            for batch in re.split(r"(?im)^\s*GO\s*$", content):
                if batch.strip():
                    cursor.execute(batch)
                    while cursor.nextset():
                        pass
            cursor.execute("INSERT dbo.migrations(name, checksum) VALUES (?, ?)", path.name, checksum)
            print(f"Applied: {path.name}")
        connection.commit()


if __name__ == "__main__":
    migrate()
