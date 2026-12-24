"""Run immutable migrations on an inbound-blocked VM in the SQL private network."""

import argparse
import base64
import io
import json
import os
import shlex
import tarfile
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

from azure.identity import DefaultAzureCredential

ROOT = Path(__file__).resolve().parent.parent
PREPARE = """set -euo pipefail
trap 'echo "Private migration failed"; tail -n 30 /var/log/visitors-db-setup.log' ERR
if [ ! -x /opt/visitors-db/bin/python ]; then
  apt-get update >/var/log/visitors-db-setup.log 2>&1
  apt-get install -y python3-venv curl >>/var/log/visitors-db-setup.log 2>&1
  curl --fail --silent --show-error --location https://packages.microsoft.com/config/ubuntu/24.04/packages-microsoft-prod.deb -o /tmp/visitors-ms.deb
  dpkg -i /tmp/visitors-ms.deb >>/var/log/visitors-db-setup.log 2>&1
  apt-get update >>/var/log/visitors-db-setup.log 2>&1
  ACCEPT_EULA=Y apt-get install -y msodbcsql18 >>/var/log/visitors-db-setup.log 2>&1
  rm /tmp/visitors-ms.deb
  python3 -m venv /opt/visitors-db
fi
trap 'echo "Private migration failed at line $LINENO"' ERR
"""


def bundle(bootstrap: bool) -> str:
    paths = sorted((ROOT / "db").glob("*.py")) + [ROOT / "db" / "requirements.txt"]
    paths += sorted((ROOT / "db" / "migrations").glob("*.sql"))
    if bootstrap:
        paths.append(ROOT / "infra" / "grant_access.py")
    data = io.BytesIO()
    with tarfile.open(fileobj=data, mode="w:gz") as archive:
        for path in paths:
            archive.add(path, arcname=path.relative_to(ROOT), recursive=False)
    return base64.b64encode(data.getvalue()).decode("ascii")


class Azure:
    def __init__(self):
        self.credential = DefaultAzureCredential()

    def request(self, method: str, url: str, data=None, *, allow_missing=False):
        if url.startswith("https://management.azure.com/"):
            url = url.removeprefix("https://management.azure.com")
        if not url.startswith("/"):
            raise ValueError("Azure operation URL must use the ARM management endpoint")
        token = self.credential.get_token("https://management.azure.com/.default").token
        request = urllib.request.Request(
            "https://management.azure.com" + url,
            data=json.dumps(data).encode() if data is not None else None,
            headers={"Authorization": "Bearer " + token, "Content-Type": "application/json"},
            method=method,
        )
        for attempt in range(18):
            try:
                with urllib.request.urlopen(request, timeout=90) as response:
                    body = response.read()
                    result = json.loads(body) if body else {}
                    operation = response.headers.get("Azure-AsyncOperation") or response.headers.get("Location")
                if method != "GET" and operation:
                    for _ in range(120):
                        progress = self.request("GET", operation, allow_missing=method == "DELETE")
                        if progress is None and method == "DELETE":
                            return result
                        state = progress.get("status") or progress.get("properties", {}).get("provisioningState")
                        if state == "Succeeded":
                            return result
                        if state in {"Failed", "Canceled", "Cancelled"}:
                            raise RuntimeError(f"Azure operation failed: {state}")
                        time.sleep(5)
                    raise TimeoutError("Azure control-plane operation did not complete")
                return result
            except urllib.error.HTTPError as exc:
                if exc.code == 404 and allow_missing:
                    return None
                error = json.loads(exc.read()).get("error", {})
                if exc.code not in {409, 429, 503} or attempt == 17:
                    raise RuntimeError(f"Azure {method} failed: HTTP {exc.code}, {error.get('code')}") from None
                time.sleep(10)


def run(args):
    azure = Azure()
    vm = (
        f"/subscriptions/{args.subscription}/resourceGroups/{args.resource_group}"
        f"/providers/Microsoft.Compute/virtualMachines/{args.vm}"
    )
    command = vm + "/runCommands/visitors-migrate-" + uuid.uuid4().hex
    location = azure.request("GET", vm + "?api-version=2024-07-01")["location"]
    protected = []
    script = PREPARE + f"""
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
echo '{bundle(args.bootstrap)}' | base64 --decode | tar xz -C "$work"
cd "$work"
/opt/visitors-db/bin/pip install -q -r db/requirements.txt
export SQL_SERVER={shlex.quote(args.sql_server)}
export SQL_DATABASE=visitors
/opt/visitors-db/bin/python - <<'PY'
import os
import socket
import time
server = os.environ["SQL_SERVER"]
print("SQL DNS:", sorted({{result[4][0] for result in socket.getaddrinfo(server, 1433, type=socket.SOCK_STREAM)}}), flush=True)
for attempt in range(15):
    try:
        with socket.create_connection((server, 1433), timeout=15) as connection:
            print("SQL TCP:", connection.getpeername(), flush=True)
        break
    except OSError as error:
        if attempt == 14:
            raise
        print("Waiting for private SQL:", type(error).__name__, flush=True)
        time.sleep(5)
PY
"""
    if args.bootstrap:
        token = azure.credential.get_token("https://database.windows.net/.default").token
        protected = [{"name": "VISITORS_BOOTSTRAP_TOKEN", "value": token}]
        script += ': "${VISITORS_BOOTSTRAP_TOKEN:?Missing protected bootstrap token}"\n'
        script += "/opt/visitors-db/bin/python -m db.bootstrap " + shlex.join(
            [
                "--api-name", args.api_name, "--api-client-id", args.api_client_id,
                "--runner-name", args.vm, "--runner-client-id", args.runner_client_id,
            ]
            + (["--repair-identity-sids"] if args.repair_identity_sids else [])
        ) + "\n"
    else:
        script += "/opt/visitors-db/bin/python -m db.migrate\n"
    created = False
    try:
        azure.request("POST", vm + "/start?api-version=2024-07-01", {})
        for _ in range(90):
            view = azure.request("GET", vm + "/instanceView?api-version=2024-07-01")
            if any(s["code"] == "PowerState/running" for s in view.get("statuses", [])):
                break
            time.sleep(10)
        else:
            raise TimeoutError("Private database runner did not start")
        azure.request(
            "PUT", command + "?api-version=2024-07-01",
            {"location": location, "properties": {
                "source": {"script": script}, "protectedParameters": protected,
                "timeoutInSeconds": 1200, "asyncExecution": True,
            }},
        )
        created = True
        for _ in range(150):
            view = azure.request("GET", command + "?api-version=2024-07-01&$expand=instanceView")
            instance = view.get("properties", {}).get("instanceView", {})
            state = instance.get("executionState")
            if state in {"Succeeded", "Failed", "TimedOut", "Canceled"}:
                print(instance.get("output", ""))
                if state != "Succeeded" or instance.get("exitCode") != 0:
                    print(instance.get("error", ""))
                    raise RuntimeError(f"Private migration failed: {state}, exit {instance.get('exitCode')}")
                print("Private SQL migration succeeded")
                break
            time.sleep(10)
        else:
            raise TimeoutError("Private SQL migration timed out")
    finally:
        # Delete execution payload (including protected bootstrap parameters), not the VM.
        try:
            if created:
                azure.request("DELETE", command + "?api-version=2024-07-01")
                for _ in range(90):
                    if azure.request("GET", command + "?api-version=2024-07-01", allow_missing=True) is None:
                        break
                    time.sleep(10)
                else:
                    raise TimeoutError("Azure did not remove the migration command payload")
        finally:
            azure.request("POST", vm + "/deallocate?api-version=2024-07-01", {})
            for _ in range(90):
                view = azure.request("GET", vm + "/instanceView?api-version=2024-07-01")
                if any(s["code"] == "PowerState/deallocated" for s in view.get("statuses", [])):
                    print("Private database runner deallocated")
                    break
                time.sleep(10)
            else:
                raise TimeoutError("Private database runner did not deallocate; stop it in Azure to avoid compute charges")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--subscription", default=os.environ.get("AZURE_SUBSCRIPTION_ID"), required=False)
    parser.add_argument("--resource-group", default="m365-myaacoub")
    parser.add_argument("--vm", default="visitors-myaacoub-db-runner")
    parser.add_argument("--sql-server", default="visitors-myaacoub-sql-west3.database.windows.net")
    parser.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--api-name", default="visitors-myaacoub-api")
    parser.add_argument("--api-client-id")
    parser.add_argument("--runner-client-id")
    parser.add_argument("--repair-identity-sids", action="store_true")
    args = parser.parse_args()
    if not args.subscription:
        parser.error("--subscription is required")
    if args.bootstrap and (not args.api_client_id or not args.runner_client_id):
        parser.error("Bootstrap requires --api-client-id and --runner-client-id (not object IDs)")
    if args.repair_identity_sids and not args.bootstrap:
        parser.error("--repair-identity-sids requires --bootstrap")
    run(args)
