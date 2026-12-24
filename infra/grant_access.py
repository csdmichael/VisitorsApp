"""Grant contained database access without requiring directory-reader permissions."""

import argparse
import uuid

from db.migrate import connect


def grant(name: str, client_id: str, migrations: bool, access_token: str | None = None, *, repair_sid: bool = False):
    identifier = "[" + name.replace("]", "]]") + "]"
    sid = uuid.UUID(client_id).bytes_le
    roles = ["db_datareader", "db_datawriter"]
    if migrations:
        roles.append("db_ddladmin")
    with connect(access_token) as connection:
        cursor = connection.cursor()
        existing = cursor.execute("SELECT sid, type FROM sys.database_principals WHERE name = ?", name).fetchone()
        if existing and (bytes(existing[0]) != sid or existing[1] != "E"):
            if not repair_sid or existing[1] != "E":
                raise RuntimeError(f"Contained user {name} has a different SID; explicit identity repair is required")
            owns_objects = cursor.execute(
                "SELECT 1 WHERE EXISTS (SELECT 1 FROM sys.schemas WHERE principal_id = USER_ID(?)) "
                "OR EXISTS (SELECT 1 FROM sys.objects WHERE principal_id = USER_ID(?))",
                name, name,
            ).fetchone()
            if owns_objects:
                raise RuntimeError(f"Cannot replace contained user {name}: it owns database objects")
            print(f"Repairing contained managed identity SID for {name}")
            cursor.execute(f"DROP USER {identifier}")
            existing = None
        if not existing:
            cursor.execute(f"CREATE USER {identifier} WITH SID = 0x{sid.hex()}, TYPE = E")
        for role in roles:
            cursor.execute(f"ALTER ROLE [{role}] ADD MEMBER {identifier}")
        connection.commit()
    print(f"Granted {', '.join(roles)} to {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--client-id", required=True, help="Managed identity/application client ID, not its object ID")
    parser.add_argument("--migrations", action="store_true")
    args = parser.parse_args()
    grant(args.name, args.client_id, args.migrations)
