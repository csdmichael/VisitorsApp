#!/usr/bin/env bash
set -euo pipefail

if ! python -c "import pyodbc; assert 'ODBC Driver 18 for SQL Server' in pyodbc.drivers()"; then
  . /etc/os-release
  curl --fail --silent --show-error --location \
    "https://packages.microsoft.com/config/${ID}/${VERSION_ID}/packages-microsoft-prod.deb" \
    --output /tmp/visitors-ms-packages.deb
  dpkg -i /tmp/visitors-ms-packages.deb
  apt-get update
  ACCEPT_EULA=Y apt-get install -y msodbcsql18
  rm /tmp/visitors-ms-packages.deb
fi
exec python -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers 2
