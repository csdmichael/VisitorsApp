# Visitors App

```mermaid
flowchart LR
    Staff["System admin / Site manager"] --> UI
    Visitors["Visitors / shared kiosk"] --> UI
    subgraph Azure["Azure: m365-myaacoub"]
        subgraph B1["One Linux B1 App Service plan"]
            UI["UI Web App<br/>Ionic + Angular<br/>Node static server / API proxy"]
            API["API Web App<br/>Python + FastAPI"]
        end
        UI -->|"/api: same-origin cookies"| API
        API -->|"Managed identity + encrypted SQL"| SQL["Azure SQL<br/>Sites, staff, visitors, sessions, visits"]
        API -->|"Email OTP"| Email["Existing Azure Communication Services<br/>SendGrid supported when configured"]
    end
    subgraph GitHub["GitHub Actions: independent paths and identities"]
        UICD["frontend/** → UI workflow"]
        APICD["backend/** → API workflow"]
        DBCD["db/** → DB workflow"]
    end
    UICD -->|"OIDC / UI ZIP only"| UI
    APICD -->|"OIDC / API ZIP only"| API
    DBCD -->|"OIDC / ordered migrations only"| SQL
```

An accelerator for registering visitors and tracking daily visits at community
sites. **This is not a Microsoft product. Microsoft is not responsible for
supporting it; customers must clone, review, secure, and maintain their own
implementation.** See [Disclaimer](DISCLAIMER.md) and [MIT License](LICENSE).

## Table of contents

- [Architecture and components](#architecture-and-components)
- [Roles and access](#roles-and-access)
- [User journeys](#user-journeys)
- [Data model](#data-model)
- [Check-in rules](#check-in-rules)
- [Authentication and email](#authentication-and-email)
- [Reporting](#reporting)
- [California demo data](#california-demo-data)
- [Local development](#local-development)
- [Configuration](#configuration)
- [Azure infrastructure](#azure-infrastructure)
- [Independent deployment workflows](#independent-deployment-workflows)
- [Initial deployment and permissions](#initial-deployment-and-permissions)
- [Tests and validation](#tests-and-validation)
- [Operations and customer responsibilities](#operations-and-customer-responsibilities)
- [License and disclaimer](#license-and-disclaimer)

## Architecture and components

| Component | Location | Responsibility |
|---|---|---|
| Ionic / Angular / TypeScript UI | [frontend](frontend/) | Staff sign-in, dashboards, site selection, management forms, Excel upload, public kiosk, charts and reports |
| Node production server | [server.cjs](frontend/server.cjs) | Serve the compiled SPA and proxy `/api` to a fixed HTTPS API origin; preserve cookies and Origin |
| FastAPI application | [backend/app](backend/app/) | Validation, authorization, OTP, site/staff/visitor CRUD, check-in sessions, reporting |
| SQLAlchemy models | [models.py](backend/app/models.py) | Typed persistence models and uniqueness constraints |
| SQL database migrations | [db](db/) | Independently versioned Azure SQL schema, seed admin, migration lock and checksums |
| Demo bundle | [sample_data](backend/sample_data/) | Ten sourced California food-service sites and clearly marked synthetic visitors/attendance; explicit admin load/clear |
| Bicep infrastructure | [infra/main.bicep](infra/main.bicep) | Dedicated B1 plan, separate UI/API Web Apps, SQL server/database, email identity role |
| Identity bootstrap | [configure-ci.ps1](infra/configure-ci.ps1) | Separate GitHub OIDC identities, environment variables and narrowly scoped cloud permissions |
| SQL identity grants | [grant_access.py](infra/grant_access.py) | Contained users for the API and database migration identity |
| GitHub deployment automation | [.github/workflows](.github/workflows/) | Three independent deployments; no publish-profile passwords |

The UI has compact desktop, tablet/iPad, and mobile layouts, accessible form labels,
visible API errors, a Microsoft four-square logo header, and contributor/social links.
No visitor or reporting records are mocked in the frontend. Runtime API and UI
deployments are separate apps on the same plan, avoiding ZIP deployment overwrites.

## Roles and access

| Operation | System admin | Site manager | Visitor |
|---|---|---|---|
| Maintain sites, schedules and manager assignments | All sites | Read assigned schedules | No |
| Maintain managers and add admins | Yes | No | No |
| Pick site | All active sites | Assigned active sites only | No |
| Maintain registered visitors / Excel import | All active sites | Assigned active sites only | No |
| Activate / close daily check-in | All active sites | Assigned active sites only | No |
| Search/check in through an active kiosk | Yes | Yes | No login required |
| Historical reports | All sites, including archived sites | Assigned sites only | No |

Authorization is enforced by the API, not only by hidden UI controls. Inactive
accounts lose access immediately. Admins cannot deactivate or demote their own
account. Removing a site or visitor archives it without deleting historical visits.

## User journeys

1. **Sign in:** request a six-digit email code, then verify it. The landing page is
   authentication; only active, registered staff accounts can sign in.
2. **Choose work:** admins can create sites/assign managers or pick a site; managers
   can pick only an assigned site.
3. **Maintain a site:** edit site/address/time zone, set weekly schedules, assign
   multiple managers, and maintain staff from the admin dashboard.
4. **Register visitors:** add/edit/archive in the UI, or download the Excel template
   and upload `.xlsx` with `Name` and optional `Email` columns.
5. **Track visits:** activate today's session and open the visitor-facing kiosk.
   Opening the kiosk **logs staff out before handing the device to visitors**.
6. **Check in:** type at least two name characters, select a matching visitor,
   receive a success message for one second, and return to the same search screen.
   The visited/registered gadget updates immediately.
7. **Report:** filter historical visits by UTC date range and authorized site;
   review daily charts, site rollups and the visit table.

Excel import validates the entire workbook before committing: up to 5 MB compressed,
30 MB uncompressed, and 10,000 rows. Invalid rows reject the entire import; formulas
are rejected. Identical names are permitted because different people can share a name.

## Data model

```mermaid
erDiagram
    STAFF ||--o{ SITES_MANAGERS : assigned
    SITES ||--o{ SITES_MANAGERS : managed
    SITES ||--o{ SITE_SCHEDULE : scheduled
    SITES ||--|| EVENTS : hosts
    EVENTS ||--o{ REGISTERED_VISITORS : registers
    SITES ||--o{ CHECKIN_SESSIONS : opens
    REGISTERED_VISITORS ||--o{ VISITS : records
    CHECKIN_SESSIONS ||--o{ VISITS : contains
    STAFF ||--o{ LOGIN_SESSIONS : authenticates
```

| Entity | Key fields and constraints |
|---|---|
| `staff` | `id`, `name`, unique normalized `email`, `role` (`admin`/`manager`), `is_active` |
| `system_admins`, `site_managers` | SQL views exposing the requested persona lists from `staff`; a single authentication identity avoids duplicate emails across roles |
| `sites` | `id`, `name`, `state`, `zip`, `city`, `address`, IANA `time_zone`, `is_active`, nullable `demo_dataset` |
| `sites_managers` | Composite primary key `(site_id, manager_id)`; many-to-many assignments |
| `site_schedule` | `id`, `site_id`, weekday Monday=0 through Sunday=6, local `start_at`, `end_at`; one interval per weekday |
| `events` | One registration event per site, created automatically with the site |
| `registered_visitors` | `id`, `event_id`, `name`, optional `email`, `is_active` |
| `checkin_sessions` | `id`, `site_id`, local `day`, random kiosk `token`, `active`; unique `(site_id, day)` |
| `visits` | `id`, UTC `timestamp`, `visitor_id`, `session_id`; unique `(visitor_id, session_id)` |
| `otp_codes` | Salted PBKDF2 digest, expiry, attempt count and single-use flag; no plaintext codes |
| `login_sessions` | SHA-256 digest of a random cookie token, staff ID, expiry; no plaintext session tokens |
| `migrations` / `schema_version` | Applied SQL checksums/version; the API refuses startup against an incompatible schema |

The initial database migration seeds **Michael Yaacoub**
(`myaacoub@microsoft.com`) as an active system administrator. SQLite development
initialization seeds the same account.

## Check-in rules

- "Each visitor can check in once" means **once per daily site session**. This
  allows a registered visitor to return on later days and creates historical visits.
- Daily boundaries and opening hours use the site's IANA time zone; visit timestamps
  are stored in UTC.
- With no weekly schedule configured, staff may activate the site on any day.
  Once schedules exist, activation and visitor check-in require an open interval.
- Overnight intervals are not supported: split hours across weekdays.
- A manager must activate each day's session. Old-day sessions automatically stop
  accepting check-ins.
- Closing a session stops its kiosk; reactivation retains today's session/visits
  but rotates the random kiosk URL, invalidating the old URL.
- A database unique constraint prevents duplicate check-ins, including concurrent
  requests. Visitors registered at another site cannot use the kiosk.
- Kiosk autocomplete returns names and check-in flags only, not emails, and is
  capped at 20 matches.
- Staff must sign in again to manage the site after giving a device to visitors.

## Authentication and email

OTP codes expire in 10 minutes, allow five verification attempts, are single-use,
and have a one-minute resend cooldown. Session cookies last 12 hours and are
`HttpOnly`, `Secure` in Azure, and `SameSite=Strict`. Staff writes validate the
browser's Origin against `PUBLIC_ORIGIN`.

Unknown/inactive accounts receive a generic request response to avoid explicitly
revealing account membership. Delivery failures are surfaced and logged without
logging the code. Tokens and email-provider secrets must never be committed.

SendGrid is used when `SENDGRID_API_KEY` is configured. No SendGrid resource was
found in the requested resource group; its existing **secmon-acs / secmon-email**
services are supported instead, using a verified Azure-managed sender and the API's
managed identity. Provisioning grants only communication-service read/write, not
key retrieval or deletion. ACS acceptance is not proof of delivery to an inbox;
monitor email delivery outcomes and sender reputation in production.

## Reporting

`GET /api/reports?start=YYYY-MM-DD&end=YYYY-MM-DD&site_id=...` returns:

- Total visits and distinct registered visitors.
- Per-site visits, distinct visitors, and current active registration counts.
- A daily visit series including zero-visit dates.
- The latest 1,000 detailed visit rows in the filtered range.

The range is inclusive by UTC day and limited to 366 days. Totals/charts include
all matching visits even when the detail table reaches the 1,000-row limit.
Archived sites/visitors remain in history. Browser timestamps display in the
browser's local time zone. UI pagination and CSV export operate on the returned
detail rows; they do not bypass the server's role scope.

## Local development

Prerequisites: Python 3.13 and Node 24 LTS (or compatible Node 22.12+). Node 26
is outside this Angular version's supported range. Azure CLI login is required
when using real SQL or ACS identities.

From the repository root, in PowerShell:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
Copy-Item backend\.env.example backend\.env
Set-Location backend
..\.venv\Scripts\python.exe -m app.local_init
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

In another terminal:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Open `http://localhost:4200`. Angular's development proxy forwards `/api` to
`http://localhost:8000`. Configure real SendGrid or ACS delivery in the ignored
local environment file; normal development never returns or logs OTP codes.
`TESTING=true` skips email delivery for automated tests only, does not reveal a
code, and **must never be enabled in Azure**.

For a production UI build:

```powershell
Set-Location frontend
npm run build
$env:API_URL = "https://your-api-app.azurewebsites.net"
npm start
```

## Configuration

| Setting | Component | Purpose |
|---|---|---|
| `API_URL` | Node UI server | Required fixed HTTPS API origin; cannot contain credentials/path/query/fragment |
| `PORT` | Node UI server | Listening port, defaults to 8080; set by App Service |
| `SQL_SERVER` | API / migration runner | Azure SQL fully-qualified hostname; enables Entra token authentication |
| `SQL_DATABASE` | API / migration runner | Database name, defaults to `visitors` |
| `DATABASE_URL` | API local development | SQLite URL used only when `SQL_SERVER` is absent |
| `PUBLIC_ORIGIN` | API | Trusted browser UI origin for authenticated mutations |
| `COOKIE_SECURE` | API | `true` in Azure; `false` only for local HTTP |
| `SENDGRID_API_KEY` | API | Optional SendGrid credential; store in protected App Service settings or Key Vault |
| `ACS_ENDPOINT` | API | Existing ACS endpoint; uses `DefaultAzureCredential` |
| `EMAIL_FROM` | API | Verified sender for the configured provider |
| `TESTING` | API tests only | Skips delivery; never a production setting |

The API uses `DefaultAzureCredential` for Azure SQL and ACS. In Azure it uses the
API Web App's system-assigned identity. For local scripts and DB Actions it uses
the Azure CLI login (interactive or federated). SQL connections require ODBC Driver
18 and encryption. The API startup script installs the driver if absent.

## Azure infrastructure

**Deployment caveat:** infrastructure provisioning succeeded, but this
subscription's SQL server remains `publicNetworkAccess=Disabled` after ARM/CLI
updates. Firewall creation returns `DenyPublicEndpointEnabled`; initial migrations,
database identity grants, live API startup and OTP delivery cannot be verified
until approved SQL networking is available. Do not interpret a successful code
upload or UI page load as a working end-to-end Azure deployment. Remediate the
subscription/network restriction or provision approved private connectivity and
a migration runner on that network; do not relax organizational policies.

The target subscription is `cf824570-a8ba-497a-a184-0a52f1830aa9`, resource group
`m365-myaacoub`.

| Resource | Name | Configuration |
|---|---|---|
| Linux App Service plan | `visitors-myaacoub-plan` | New B1, one worker, West US 2 |
| UI Web App | `visitors-myaacoub-ui` | Node 24 LTS; compiled SPA plus built-in Node proxy |
| API Web App | `visitors-myaacoub-api` | Python 3.13; explicit FastAPI startup; managed identity |
| SQL server | `visitors-myaacoub-sql-west3` | West US 3; Entra-only authentication, TLS 1.2 |
| SQL database | `visitors` | Basic 2 GB; local backup redundancy |
| Email | Existing `secmon-acs` and `secmon-email` | Reused rather than provisioning another email service |

West US 2 and East US 2 rejected new SQL servers during provisioning; West US 3
accepted the server. The subscription prohibits geo-redundant SQL backups, so the
database explicitly uses local redundancy. Bicep parameters allow selecting other
regions/names for another environment. Do not blindly redeploy infrastructure over
existing resources; review what-if first.

## Independent deployment workflows

| Workflow | Automatic trigger | Deployment target |
|---|---|---|
| [Deploy UI](.github/workflows/ui.yml) | Push to `main` changing `frontend/**` or its own workflow file | UI Web App only |
| [Deploy API](.github/workflows/api.yml) | Push to `main` changing `backend/**` or its own workflow file | API Web App only |
| [Deploy DB](.github/workflows/db.yml) | Push to `main` changing `db/**` or its own workflow file | Database migrations only |

All three support manual `workflow_dispatch`. An API-only change does not trigger
UI or DB; a UI-only change does not trigger API or DB. A commit changing multiple
components intentionally triggers the respective workflows. README/license/infra
changes do not automatically redeploy the app. Each component has its own
concurrency group and GitHub environment and uses a separate OIDC application:
`ui-production`, `api-production`, `db-production`.

UI builds production Angular, validates the Node server, and deploys only its
compiled static files/server. API runs Ruff and pytest, then deploys only API
source, dependencies and startup script. DB installs the SQL driver, temporarily
allows its runner IP, runs transactional checksum-validated SQL migrations, and
removes the temporary firewall rule even on failure.

There are no cross-workflow deployment dependencies. **Apply an additive DB
migration before deploying an API that requires it.** The API does not migrate the
database during startup or deployment; this is deliberate isolation. For breaking
schema changes, use expand/contract releases: add compatible columns/tables, deploy
compatible API versions, and remove old schema only in a subsequent DB release.

## Initial deployment and permissions

An Azure administrator first provisions infrastructure (this creates billable
resources):

```powershell
az deployment group what-if -g m365-myaacoub --template-file infra\main.bicep `
  --parameters prefix=visitors-myaacoub sqlAdminId="<Entra user object ID>" `
  sqlAdminName="<Entra admin UPN>" emailFrom="<verified email sender>"
az deployment group create -g m365-myaacoub --template-file infra\main.bicep `
  --parameters prefix=visitors-myaacoub sqlAdminId="<Entra user object ID>" `
  sqlAdminName="<Entra admin UPN>" emailFrom="<verified email sender>"
```

Before SQL scripts can run, permit the administrator's outbound IP and the API's
outbound IP addresses on the SQL firewall. Do not enable broad "all Azure services"
access. Verify the subscription permits the chosen SQL network configuration.

As the configured Entra SQL administrator:

```powershell
$env:SQL_SERVER = "visitors-myaacoub-sql-west3.database.windows.net"
$env:SQL_DATABASE = "visitors"
.\.venv\Scripts\python.exe db\migrate.py
.\.venv\Scripts\python.exe -m infra.grant_access `
  --name visitors-myaacoub-api --principal-id "<API managed identity object ID>"
.\infra\configure-ci.ps1
.\.venv\Scripts\python.exe -m infra.grant_access `
  --name visitors-myaacoub-db-github --principal-id "<DB GitHub identity object ID>" --migrations
```

The bootstrap script creates the GitHub environments and variables:
`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`,
`AZURE_RESOURCE_GROUP`, `AZURE_UI_APP`, `AZURE_API_APP`, `AZURE_SQL_SERVER_NAME`,
`AZURE_SQL_SERVER`. It requires Azure app-registration/RBAC rights and GitHub
repository administration. UI/API identities have Website Contributor scoped to
their respective Web App only. The DB identity has a custom SQL firewall role
scoped to the SQL server plus contained `db_datareader`, `db_datawriter`, and
`db_ddladmin` access. The API has reader/writer access but no DDL rights.

Add appropriate environment approval rules in GitHub before treating the
accelerator as production. Applied migration files are immutable: add a new
numbered SQL file instead of changing an already-applied file.

## Tests and validation

```powershell
Set-Location backend
..\.venv\Scripts\ruff.exe check .
..\.venv\Scripts\python.exe -m pytest -q
Set-Location ..\frontend
npm run build
npm run test:server
```

Backend tests cover role/site scoping, no-auth kiosk check-in, duplicate prevention
and later-day return visits, closure/token rotation, schedules, Excel import
validation/atomicity, soft-delete history, OTP expiry/attempts/single-use cookies,
inactive accounts, and cross-origin rejection. In-memory SQLite tests are fast
behavior tests; run real Azure SQL migrations and a deployed smoke test before
release to verify driver/authentication/dialect differences.

Node tests cover the static server, SPA fallback, fixed-origin HTTPS proxy/cookie
forwarding, invalid configuration, and missing build handling. Browser validation
should exercise sign-in → site → visitor → kiosk → report at mobile/tablet/desktop
sizes. Check `/api/health` on the API and UI proxy after deployment.

## Operations and customer responsibilities

- Monitor App Service availability, SQL performance and email delivery; configure
  alerts, backup/restore exercises and log retention.
- Review costs: two apps share one B1 worker and therefore share CPU/memory capacity.
  B1 has no deployment slots; production deployments can briefly interrupt requests.
- Use organizational privacy/consent and data-retention rules before uploading
  personal visitor data. Protect staff endpoints and restrict SQL access.
- The random kiosk URL is a bearer capability: share it only with the intended
  visitor device, never publish it, and close/rotate it after use. It is not a
  tamper-proof or identity-verifying attendance system.
- Consider edge-level rate limiting/WAF, security monitoring, secure secrets
  storage, accessible-device testing and load testing before broader deployment.
- Purge expired login/OTP records and visitor history according to an approved
  retention policy. No automatic destructive retention policy is supplied.
- Keep dependencies and cloud runtimes current; customers own upgrades and support.
- Report downloads are scoped, but downloaded Excel/CSV files remain the customer's
  responsibility.

## License and disclaimer

Copyright (c) 2026 **Michael Yaacoub @ Microsoft**. Distributed under the
[MIT License](LICENSE). This accelerator is not a Microsoft product; Microsoft
does not provide support. Customers are responsible for cloning and maintaining
their implementation. See the full [Disclaimer](DISCLAIMER.md).

Contributor: Michael Yaacoub | Sr Solution Engineer |
[LinkedIn](https://www.linkedin.com/in/michael-yaacoub-7a46436/) |
[GitHub](https://github.com/csdmichael/VisitorsApp).
