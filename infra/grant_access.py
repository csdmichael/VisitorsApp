"""Grant contained database access without requiring directory-reader permissions."""

import argparse
import uuid

from db.migrate import connect


def grant(name: str, principal_id: str, migrations: bool):
    identifier = "[" + name.replace("]", "]]") + "]"
    sid = uuid.UUID(principal_id).bytes_le.hex()
    roles = ["db_datareader", "db_datawriter"]
    if migrations:
        roles.append("db_ddladmin")
    with connect() as connection:
        cursor = connection.cursor()
        if not cursor.execute("SELECT 1 FROM sys.database_principals WHERE name = ?", name).fetchone():
            cursor.execute(f"CREATE USER {identifier} WITH SID = 0x{sid}, TYPE = E")
        for role in roles:
            cursor.execute(f"ALTER ROLE [{role}] ADD MEMBER {identifier}")
        connection.commit()
    print(f"Granted {', '.join(roles)} to {name}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--name", required=True)
    parser.add_argument("--principal-id", required=True)
    parser.add_argument("--migrations", action="store_true")
    args = parser.parse_args()
    grant(args.name, args.principal_id, args.migrations)
