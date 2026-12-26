# Visitors App

## Architecture diagrams

### Solution architecture

![Visitors App solution architecture: devices, shared B1 plan, UI, FastAPI, SQL, email, independent CI/CD and optional future AI](<docs/Visitors App - Solution Architecture.png>)

The blue Phase 1 paths connect staff and visitor devices to the UI, API, email
service and database. The purple dashed paths describe an **optional future
Phase 2**, not deployed functionality. Two independently deployed Web Apps share
one B1 plan. [Read the solution walkthrough](#solution-architecture-walkthrough).

### Data model and user flow

![Visitors App data model and user flow: staff, site assignments, schedules, registered visitors, visits, OTP and role-specific screens](<docs/Visitors App - Data Model and User Flow.png>)

The upper half explains registration, site ownership and transactional attendance;
the lower half follows staff sign-in, site selection, visitor maintenance, kiosk
check-in and reports. [Read the data and flow walkthrough](#data-and-flow-walkthrough).

### Phase 2: Agentic AI and security

![Future Visitors App agentic AI architecture: Copilot Studio, Agent 365, Entra ID, MCP and AI gateway, Foundry, approvals and security operations](<docs/Visitors App - Phase 2 Agentic AI and Security.png>)

This is a **future design only**: governed agents call narrowly scoped API tools,
not the database, with human approval for writes and centralized monitoring.
[Read the Phase 2 walkthrough](#phase-2-walkthrough).

**Diagram scope:** these supplied design snapshots are preserved unmodified.
Some labels are conceptual or recommended, rather than a statement of the current
implementation: staff authentication uses **OTP plus server-side session cookies,
not JWT**; the deployed email integration reuses **Azure Communication Services**
because no SendGrid service was found; SQL uses **managed identity**, not a stored
SQL password. Key Vault, Application Insights and the Phase 2 services shown are
recommendations/designs, not provisioned features. The private SQL connectivity
is documented [below](#azure-infrastructure).

An accelerator for registering visitors and tracking daily visits at community
sites. **This is not a Microsoft product. Microsoft is not responsible for
supporting it; customers must clone, review, secure, and maintain their own
implementation.** See [Disclaimer](DISCLAIMER.md) and [MIT License](LICENSE).

## Table of contents

- [Architecture and components](#architecture-and-components)
  - [Solution architecture walkthrough](#solution-architecture-walkthrough)
  - [Data and flow walkthrough](#data-and-flow-walkthrough)
  - [Phase 2 walkthrough](#phase-2-walkthrough)
- [Additional guides](#additional-guides)
- [Deployed URLs](#deployed-urls)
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
- [Microsoft Learn references](#microsoft-learn-references)

## Additional guides

- [Azure consumption (ACR) and value estimate](docs/AZURE-ACR-README.md) —
  environment-by-environment planning assumptions and projected Azure costs.
- [Administrator installation guide](docs/ADMIN-INSTALL-README.md) — prerequisites,
  provisioning, private SQL, deployment and verification.
- [User guide](docs/USER-GUIDE-README.md) | [PDF](docs/USER-GUIDE.pdf) —
  illustrated administrator, manager and visitor workflows.

## Architecture and components

### Solution architecture walkthrough

Read the solution diagram from left to right:

1. **People and devices:** admins manage every site; managers work only with
   assigned sites. Desktop, tablet/iPad and phone layouts use the same responsive
   Ionic/Angular application. Visitors use an already activated kiosk and do not
   authenticate.
2. **UI-to-API boundary:** the production Node server serves the built SPA and
   proxies `/api` to FastAPI over HTTPS. Browsers stay on the UI origin. The
   diagram's JWT label describes an earlier concept; implemented staff sessions
   use a secure HttpOnly cookie, with only its digest stored in SQL.
3. **Password-free staff sign-in:** the API sends a short-lived OTP through
   configured SendGrid or ACS, verifies the code, and creates the staff session.
   Provider credentials/identities stay server-side. Visitors never receive OTPs.
4. **Persistence:** only the API connects to Azure SQL during normal app use. It validates roles and
   site assignments before CRUD, kiosk operations and reports. The API's managed
   identity receives database reader/writer permissions, not migration privileges.
   A dedicated private-network VM applies migrations separately.
5. **Security and operations:** managed identity is implemented. Key Vault,
   Application Insights, alerting and broader threat protection shown in the
   diagram are recommended operational additions; application logging alone does
   not implement those services.
6. **Independent delivery:** path-filtered UI, API and DB workflows deploy their
   own artifacts using separate GitHub OIDC identities. Shared compute does not
   mean shared deployment content. Apply compatible schema additions before an API
   release that requires them.

The dashed AI branch attaches to the API without replacing the core app. No
Copilot Studio, Agent 365, APIM/MCP or Foundry dependency is needed for Phase 1.

### Data and flow walkthrough

The data diagram separates **staff identity**, **site administration**,
**registration**, and **visit transactions**:

- System admins and managers are represented by one normalized `staff` table and
  SQL persona views. `sites_managers` is the many-to-many assignment boundary.
- Sites hold addresses/time zones and weekly schedules. Archive flags remove
  sites from active selection while keeping real attendance history.
- Each implemented site owns an `events` registration container. Registered
  visitors reference that event, rather than directly referencing a site as the
  simplified diagram suggests.
- A `checkin_sessions` row represents one local site/day. Visits reference both
  the visitor and the session; their unique pair enforces one check-in per daily
  session, including concurrent requests.
- OTP digests and staff session digests are supporting authentication data; the
  diagram does not depict every implementation table or demo marker.

The screen flow is: **sign in → role-specific workspace → pick an authorized site
→ maintain visitors or activate check-in → kiosk/reporting**. Admins additionally
create sites, configure schedules, assign managers and maintain staff. Excel
import and manual registration both persist through the API. Opening a kiosk
logs staff out before the shared device is handed to visitors; each success resets
the search after one second while updating the visit counter. Historical reports
apply the same role/site boundary, including archived history.

The detailed [data model](#data-model) below is the source of truth for actual
table names and constraints; the supplied image is a conceptual overview.

### Phase 2 walkthrough

**Not implemented or deployed.** The third diagram proposes three workflows:
a daily attendance digest, no-show follow-up drafts, and roster intake from Excel
with manager approval. It also proposes a conversational Visitor Ops agent.

| Diagram step | Proposed behavior |
|---|---|
| 1 | A manager asks an agent in Teams/Microsoft 365 Copilot, or a schedule/event starts an agent flow. |
| 2 | The agent has a distinct Entra agent identity and is registered/governed through Agent 365. |
| 3 | The agent invokes selected Visitors API operations exposed as MCP tools through API Management. Delegated calls need an explicitly designed on-behalf-of identity flow. |
| 4 | The gateway validates token issuer/audience and applies tool access, quotas, rate limits and logging before forwarding. |
| 5 | FastAPI rechecks the caller's application role and site assignments; the agent cannot choose another manager's site or bypass authorization. SQL remains the system of record. |
| 6 | Model calls go through an AI gateway to Foundry, with model routing, token limits and appropriate content-safety controls. |
| 7 | A manager reviews/approves roster or other writes before a narrowly scoped API operation commits them. |
| 8 | Correlated gateway, agent and API telemetry flows to Application Insights/Log Analytics; Defender and optional Sentinel provide configured threat detection. |

The proposed tool names (`list_sites`, `get_schedule`, `search_visitors`,
`attendance_summary`, `register_visitors`) are **design examples**, not current
MCP endpoints. Read operations should be least privilege. Write approvals must be
verified by the server, not inferred from a model saying approval occurred.
Agents must never receive database credentials or execute arbitrary SQL.

This extension would require new OAuth/delegated-identity support in the API,
tool allowlists, an approval/audit model, privacy and prompt-injection protections,
and resource/licensing validation. Current OTP browser cookies are not an
on-behalf-of OAuth implementation. Likewise, site filtering is enforced in the
application today; the images do not imply that SQL row-level-security policies
or every pictured security service have been configured.

### Implemented runtime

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
        API -->|"VNet integration + private endpoint<br/>Managed identity + encrypted SQL"| SQL["Azure SQL<br/>Public network disabled"]
        API -->|"Email OTP"| Email["Existing Azure Communication Services<br/>SendGrid supported when configured"]
    end
    subgraph GitHub["GitHub Actions: independent paths and identities"]
        UICD["frontend/** → UI workflow"]
        APICD["backend/** → API workflow"]
        DBCD["db/** → DB workflow"]
    end
    UICD -->|"OIDC / UI ZIP only"| UI
    APICD -->|"OIDC / API ZIP only"| API
    DBCD -->|"OIDC / ARM Run Command"| Runner["Private migration VM<br/>Managed identity<br/>Deallocated after execution"]
    Runner -->|"Private endpoint / ordered migrations only"| SQL
```

| Component | Location | Responsibility |
|---|---|---|
| Ionic / Angular / TypeScript UI | [frontend](frontend/) | Staff sign-in, dashboards, site selection, management forms, Excel upload, public kiosk, charts and reports |
| Node production server | [server.cjs](frontend/server.cjs) | Serve the compiled SPA and proxy `/api` to a fixed HTTPS API origin; preserve cookies and Origin |
| FastAPI application | [backend/app](backend/app/) | Validation, authorization, OTP, site/staff/visitor CRUD, check-in sessions, reporting |
| SQLAlchemy models | [models.py](backend/app/models.py) | Typed persistence models and uniqueness constraints |
| SQL database migrations | [db](db/) | Independently versioned Azure SQL schema, seed admin, migration lock and checksums |
| Demo bundle | [sample_data](backend/sample_data/) | Ten sourced California food-service sites and clearly marked synthetic visitors/attendance; explicit admin load/clear |
| Bicep infrastructure | [infra/main.bicep](infra/main.bicep) | Dedicated B1 plan, separate UI/API Web Apps, SQL server/database, email identity role |
| Private SQL connectivity | [private-network.bicep](infra/private-network.bicep) | Isolated VNet, SQL private endpoint/DNS, migration VM with no public inbound |
| Private migration executor | [deploy.py](db/deploy.py) | Start runner, execute checked-out migrations via ARM, delete execution payload and deallocate |
| Identity bootstrap | [configure-ci.ps1](infra/configure-ci.ps1) | Separate GitHub OIDC identities, environment variables and narrowly scoped cloud permissions |
| SQL identity grants | [grant_access.py](infra/grant_access.py) | Contained users for the API and private runner managed identities |
| GitHub deployment automation | [.github/workflows](.github/workflows/) | Three independent deployments; no publish-profile passwords |

The UI has compact desktop, tablet/iPad, and mobile layouts, accessible form labels,
visible API errors, a Microsoft four-square logo header, and contributor/social links.
No visitor or reporting records are mocked in the frontend. Runtime API and UI
deployments are separate apps on the same plan, avoiding ZIP deployment overwrites.

## Deployed URLs

- **User interface:** [https://visitors-myaacoub-ui.azurewebsites.net](https://visitors-myaacoub-ui.azurewebsites.net)
- **API Swagger UI:** [https://visitors-myaacoub-api.azurewebsites.net/docs](https://visitors-myaacoub-api.azurewebsites.net/docs)

The API connects to Azure SQL through private connectivity; SQL public access
remains disabled. Check live database readiness through
[the API health endpoint](https://visitors-myaacoub-api.azurewebsites.net/api/health)
or [the UI proxy health endpoint](https://visitors-myaacoub-ui.azurewebsites.net/api/health).
Email sign-in requires an active staff account and delivery from the configured
verified ACS sender.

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
| Load/clear synthetic demo bundle | Yes | No | No |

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

## California demo data

The repository includes **10 sourced California food-service sites, 400 fictional
registered visitors (40 per site), 514 closed daily sessions and 11,484 synthetic
visits** in [backend/sample_data](backend/sample_data/). No attendance or visitor
identity represents a real person or an organization's actual performance.
Organization names, addresses and selected weekly service intervals come from
public sources checked December 24, 2026.

### Bundle and sources

| File | Purpose |
|---|---|
| [official_sites.json](backend/sample_data/official_sites.json) | Site details, service windows, source URLs, known closures and provenance notes |
| [dataset.json](backend/sample_data/dataset.json) | Complete API-loadable JSON bundle |
| [sites.csv](backend/sample_data/sites.csv) | Sites and provenance |
| [schedules.csv](backend/sample_data/schedules.csv) | Weekly local-time schedules, Monday=0 through Sunday=6 |
| [registered_visitors.csv](backend/sample_data/registered_visitors.csv) | Fictional names, no personal emails |
| [sessions.csv](backend/sample_data/sessions.csv) | Historical daily site sessions |
| [visits.csv](backend/sample_data/visits.csv) | UTC attendance transactions |
| [generate.py](backend/sample_data/generate.py) | Reproducible offline generator, no database writes |

| Site | City | Selected service interval | Public source |
|---|---|---|---|
| St. Anthony's Dining Room | San Francisco | Weekday dine-in lunch, 10:00–13:30 | [Operator](https://www.stanthonysf.org/services/dining-room/) · [Directory](https://www.sfserviceguide.org/services/305) |
| St. Francis Catholic Kitchen | Santa Cruz | Weekday lunch, 12:00–13:00 | [Operator](https://stfrancissoupkitchen.org/soup-kitchen/) |
| Loaves & Fishes Dining Room | Sacramento | Weekdays 11:30–13:00; weekends 11:00–12:30 | [Resource directory](https://www.icarol.info/ResourceView2.aspx?org=2264&agencynum=4092936) |
| Father Joe's Villages Franklin Antonio Public Lunch | San Diego | Monday–Saturday 11:00–12:30; Sunday 09:30–11:30 | [Operator](https://my.neighbor.org/get-help/) |
| St. Vincent de Paul Dining Room | Oakland | Tuesday–Saturday lunch, 10:45–12:45 | [City directory](https://www.oaklandca.gov/Community/Food-Services/Food-Distribution-in-Oakland) · [Operator](https://www.svdp-alameda.org/resources.html) |
| SLO Food Bank Pantry | San Luis Obispo | Monday/Wednesday/Friday 12:00–17:00 | [Operator](https://www.slofoodbank.org/en/food-locator/) · [Address](https://www.slofoodbank.org/en/contact/) |
| Immanuel Presbyterian Church Food Pantry | Los Angeles | Wednesday/Friday 09:00–12:00 | [Operator](https://www.immanuelpres.org/food-pantry-services) |
| Catholic Charities Christ the King Community Market | San Jose | Friday 16:00–17:30 | [Operator](https://www.ccscc.org/free-food-distribution) |
| Good News Rescue Mission Dining Hall | Redding | Friday grocery giveaway, 08:00–10:00 | [Operator](https://gnrm.org/services/food-services/) · [Address](https://www.icarol.info/ResourceView2.aspx?org=2273&agencynum=7155978) |
| The Salvation Army Bakersfield Food Pantry | Bakersfield | Monday–Thursday 13:00–16:00 | [Resource directory](https://www.icarol.info/ResourceView2.aspx?org=2285&agencynum=5643210) |

These are selected food-service windows, not a complete shelter-intake or
operating-hours directory. St. Anthony's weekend hours are deliberately omitted
because the sources distinguish daily service from weekday dine-in hours. Known
published SLO and Catholic Charities holiday closures are excluded. Other holiday
exceptions, eligibility rules, supply shortages and monthly household limits are
not simulated. Confirm hours directly before using this information operationally.

### Load, report and clear

1. Apply [migration 002](db/migrations/002_demo_dataset.sql) and deploy the updated
   API/UI. The API requires schema version **2**; local SQLite initialization adds
   the marker/index to an existing development database without resetting data.
2. Sign in as a system administrator and select **Load demo data** on the workspace.
   The dashboard shows available/loaded counts and the UTC report date range.
   Loading is explicit, never automatic on startup or deployment.
3. Open Reports and filter **September 25–December 24, 2026 UTC** to include all
   11,484 synthetic visits. The 90 local service days span September 25–December
   23; late California activity can fall on the following UTC day.
4. Use **Clear demo data** and confirm the destructive-action warning when done.

The endpoints are admin-only `GET /api/demo`, `POST /api/demo/load`, and
`POST /api/demo/clear` with `{"confirmation":"CLEAR DEMO DATA"}`. A duplicate load
returns 409 until the existing bundle is cleared. Seeded sessions are closed and
get random kiosk tokens on import. Demo sites have badges; reports and CSV exports
identify included demo data without changing existing authorization boundaries.
Managers never request demo endpoints.

Every exported row carries `demo_dataset=ca-food-demo-v1`; loaded sites persist
that marker and use a `[DEMO CA]` prefix. Visitor names start `[DEMO]`. Clear
permanently removes **only tagged sites and their related schedules, assignments,
events, visitors, sessions and visits**. Untagged records (even similarly named
sites) and all staff accounts are retained. Renaming/archiving a tagged site does
not evade cleanup. New visitors/visits added to a tagged demo site will also be
deleted: never mix production data into demo sites.

Totals/charts cover all visits; the detailed table/export remains capped at 1,000
rows. Generated attendance varies by site, weekday and date, stays within selected
local service intervals, and never repeats a visitor within a daily session.

### Regenerate the sample files

From the repository root:

```powershell
.\.venv\Scripts\python.exe backend\sample_data\generate.py --as-of 2026-12-24
```

Omit `--as-of` to use the previous 90 local days relative to today. The random seed
is fixed; the same source file and reference date produce the same attendance.
Review source freshness/closures before regenerating. This overwrites JSON/CSV
files only; clear and reload explicitly to replace database demo records.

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
API Web App's system-assigned identity. For local scripts it uses
the Azure CLI login. DB Actions use their federated identity only to operate the
private migration VM; SQL connections on that VM use its managed identity.
SQL connections require ODBC Driver
18 and encryption. The API startup script installs the driver if absent.
Boolean filters use equality predicates compatible with Azure SQL `bit` columns;
SQLite tests also compile authentication, kiosk and reporting queries with the
SQL Server dialect to catch incompatible predicates before deployment.
Kiosk search returns its Boolean check-in indicator through `CASE WHEN EXISTS`,
because SQL Server does not allow a bare `EXISTS` projection.
SQLAlchemy exception logs hide bound parameters, including authentication data.

## Azure infrastructure

SQL public access is deliberately disabled. The API integrates with an isolated
VNet, and private DNS resolves the normal SQL hostname to the private endpoint
(`10.196.1.4` in this deployment). SQL connections still validate TLS using the
normal hostname, not an IP address or the `privatelink` alias.
The network template explicitly configures SQL's Proxy connection policy
(Default is not recommended for private endpoints), using TCP 1433. This simpler
network path trades some throughput/latency for a single SQL port; consider
Redirect with its required private port range for larger workloads.

GitHub-hosted runners cannot reach this private address. The DB workflow instead
uses Azure ARM to operate a dedicated VM on the VNet. Its NSG denies inbound
traffic, including SSH, except TCP replies from the SQL private endpoint's port
1433 to the runner subnet's ephemeral ports. The allow rule uses the allocated
private endpoint IP (`sqlPrivateEndpointIp`); verify the NIC address when
recreating the endpoint. It does not allow arbitrary VNet clients.
A Standard public IP provides explicit outbound
connectivity for package installation and the Azure VM agent only; it does not
expose a migration service. The executor waits for command deletion before VM
deallocation and confirms deallocation, including after failed migrations.
It waits for Azure's VM start operation to complete and checks private TCP
readiness for up to five minutes before running SQL; failures remain explicit.

The target subscription is `cf824570-a8ba-497a-a184-0a52f1830aa9`, resource group
`m365-myaacoub`.

| Resource | Name | Configuration |
|---|---|---|
| Linux App Service plan | `visitors-myaacoub-plan` | New B1, one worker, West US 2 |
| UI Web App | `visitors-myaacoub-ui` | Node 24 LTS; compiled SPA plus built-in Node proxy |
| API Web App | `visitors-myaacoub-api` | Python 3.13; one FastAPI worker on the shared B1 plan; managed identity |
| SQL server | `visitors-myaacoub-sql-west3` | West US 3; Entra-only authentication, TLS 1.2 |
| SQL database | `visitors` | Basic 2 GB; local backup redundancy |
| Isolated VNet | `visitors-myaacoub-vnet` | West US 2; `10.196.0.0/16`; delegated API, private endpoint and runner subnets |
| SQL private endpoint | `visitors-myaacoub-sql-private` | Approved; private SQL connection across regions |
| Private DNS | `privatelink.database.windows.net` | Linked to the isolated VNet |
| Migration VM | `visitors-myaacoub-db-runner` | Ubuntu 24.04; Standard_D2as_v7; managed identity; no public inbound; deallocated between executions |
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
source, dependencies, startup script and the demo sample bundle. It waits for
App Service startup and verifies both SQL health and the staff lookup using a
unique nonexistent CI account; this probe does not send an OTP.
DB sends only the
checked-out migration bundle to a dedicated private-network VM through Azure ARM
Run Command. The VM installs its SQL driver/dependencies, uses managed identity,
runs transactional checksum-validated migrations, deletes the execution payload,
and is deallocated afterward, including on migration failure. No SQL firewall
changes or permanent GitHub runner registration are required.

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

Next provision private connectivity using [private-network.bicep](infra/private-network.bicep).
Review the fixed address ranges for conflicts before deploying into another
environment. Generate an SSH public key outside the repository first; the VM
requires a key but its NSG does not allow SSH. Never commit the private key.

```powershell
az deployment group what-if -g m365-myaacoub --template-file infra\private-network.bicep `
  --parameters prefix=visitors-myaacoub sqlServerName=visitors-myaacoub-sql-west3 `
  sshPublicKey="$(Get-Content "$env:USERPROFILE\.ssh\visitors-db-runner.pub" -Raw)"
az deployment group create -g m365-myaacoub --template-file infra\private-network.bicep `
  --parameters prefix=visitors-myaacoub sqlServerName=visitors-myaacoub-sql-west3 `
  sshPublicKey="$(Get-Content "$env:USERPROFILE\.ssh\visitors-db-runner.pub" -Raw)"
az webapp config set -g m365-myaacoub -n visitors-myaacoub-api --vnet-route-all-enabled false
```

The template includes API VNet integration, so it is repeatable without manual
portal changes. Do not add SQL public firewall exceptions or enable broad
"all Azure services" access.
Keep API Route All disabled so only private traffic uses the VNet; ACS and
package downloads use App Service's normal internet egress.

As the configured Entra SQL administrator, perform the **one-time** protected
bootstrap from the repository root:

```powershell
$apiObjectId = az webapp identity show -g m365-myaacoub -n visitors-myaacoub-api --query principalId -o tsv
$runnerObjectId = az vm show -g m365-myaacoub -n visitors-myaacoub-db-runner --query identity.principalId -o tsv
$apiClientId = az ad sp show --id $apiObjectId --query appId -o tsv
$runnerClientId = az ad sp show --id $runnerObjectId --query appId -o tsv
.\.venv\Scripts\python.exe db\deploy.py `
  --subscription cf824570-a8ba-497a-a184-0a52f1830aa9 --bootstrap `
  --api-client-id $apiClientId --runner-client-id $runnerClientId
.\infra\configure-ci.ps1
az webapp restart -g m365-myaacoub -n visitors-myaacoub-api
```

Subsequent deployments use the independent DB workflow or `db\deploy.py` without
`--bootstrap`. They use the VM managed identity, not the administrator token.
Contained SQL service-principal SIDs use **client/application IDs**, not the
object IDs used for Azure RBAC. Existing mismatched SIDs cause an explicit error.
For app-owned identity users only, the administrator can rerun bootstrap with
`--repair-identity-sids`; it refuses to replace users that own database objects
and recreates the contained identities and intended roles without changing app data.
Do not run a local migration simultaneously with the DB workflow on the same VM.
If initial provisioning/bootstrap is interrupted, deallocate the runner explicitly
to stop compute charges.

The bootstrap script creates the GitHub environments and variables:
`AZURE_CLIENT_ID`, `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`,
`AZURE_RESOURCE_GROUP`, `AZURE_UI_APP`, `AZURE_API_APP`, `AZURE_SQL_SERVER_NAME`,
`AZURE_SQL_SERVER`, `AZURE_DB_RUNNER`. It requires Azure app-registration/RBAC rights and GitHub
repository administration. UI/API identities have Website Contributor scoped to
their respective Web App only. The DB GitHub identity has a custom
**Private Migration Operator** role scoped only to the migration VM:
read/start/deallocate and managed Run Command read/write/delete. It has no SQL
firewall privileges. The VM's managed identity has contained `db_datareader`,
`db_datawriter`, and `db_ddladmin` access. The API's managed identity has
reader/writer access but no DDL rights. The one-time bootstrap runs as the existing
SQL administrator using a short-lived token in protected Run Command parameters;
the execution resource is removed afterward. No token is stored in source or
GitHub secrets.

The bootstrap reads GitHub's actual OIDC subject prefix, including immutable
repository IDs when enabled, rather than assuming a legacy `repo:owner/name`
subject. Each federated credential binds to its own deployment environment.

Add appropriate environment approval rules in GitHub before treating the
accelerator as production. Applied migration files are immutable: add a new
numbered SQL file instead of changing an already-applied file.

## Tests and validation

```powershell
.\.venv\Scripts\ruff.exe check db infra
.\.venv\Scripts\python.exe -m unittest db.test_deploy -v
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
behavior tests. Demo tests cover load/clear preservation, admin-only access,
duplicate loads, complete UTC reporting totals, source hours and attendance
uniqueness. Run real Azure SQL migrations and a deployed smoke test before
release to verify driver/authentication/dialect differences.

Node tests cover the static server, SPA fallback, fixed-origin HTTPS proxy/cookie
forwarding, invalid configuration, missing build handling, manager exclusion,
admin demo actions, confirmation/cancellation and visible failures. Browser validation
should exercise sign-in → site → visitor → kiosk → report at mobile/tablet/desktop
sizes. Check `/api/health` on the API and UI proxy after deployment.

The UI is an Angular/Ionic standalone application; its production output is
`dist\browser`. The Node server requires no runtime `node_modules`. Deploy that
output together with the server and package manifests. Its proxy preserves Origin,
host-only cookies and Set-Cookie, and allows 60 seconds of upstream inactivity for
email delivery. Safe error codes are logged without URLs or tokens; normal client
disconnects are ignored. Use `localhost`, not a LAN IP, during local testing so
Origin matches. API calls include credentials, display API/connection failures,
and never persist staff credentials or authentication tokens in frontend storage.

## Operations and customer responsibilities

- Monitor App Service availability, SQL performance and email delivery; configure
  alerts, backup/restore exercises and log retention.
- Review costs: two apps share one B1 worker and therefore share CPU/memory capacity.
  B1 has no deployment slots; production deployments can briefly interrupt requests.
- The private endpoint, DNS, VM disk and outbound IP incur charges even while the
  runner is deallocated (roughly $15/month idle in this configuration; pricing
  varies). VM compute is billed while running. Verify deallocation after DB jobs.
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

## Microsoft Learn references

These official references explain the Azure components in the diagrams.
**Future/recommended** entries are learning resources, not a claim that the
accelerator provisions or implements those services.

| Area | Microsoft Learn | Relevance |
|---|---|---|
| Python/FastAPI hosting | [Deploy a Python web app to App Service](https://learn.microsoft.com/en-us/azure/app-service/quickstart-python) | Phase 1 API hosting and deployment |
| CI/CD | [Deploy with GitHub Actions](https://learn.microsoft.com/en-us/azure/app-service/deploy-github-actions) | Independent UI/API workflows and Azure federation |
| Managed identity | [App Service managed identities](https://learn.microsoft.com/en-us/azure/app-service/overview-managed-identity) | Passwordless API access to SQL/ACS |
| SQL authentication | [Microsoft Entra authentication for Azure SQL](https://learn.microsoft.com/en-us/azure/azure-sql/database/authentication-aad-overview?view=azuresql) | Token-based database connections and contained users |
| Private API egress | [App Service VNet integration](https://learn.microsoft.com/en-us/azure/app-service/overview-vnet-integration) | API connectivity to the SQL private endpoint |
| Private SQL | [Azure SQL private endpoints](https://learn.microsoft.com/en-us/azure/azure-sql/database/private-endpoint-overview?view=azuresql) | Private DNS and SQL with public access disabled |
| Private DB deployment | [Managed Run Command on Linux VMs](https://learn.microsoft.com/en-us/azure/virtual-machines/linux/run-command-managed) | ARM execution, protected parameters and execution-state/exit-code checks |
| OTP delivery | [Send email with Azure Communication Services](https://learn.microsoft.com/en-us/azure/communication-services/quickstarts/email/send-email) | Existing ACS email integration |
| Secrets | [Azure Key Vault overview](https://learn.microsoft.com/en-us/azure/key-vault/general/overview) | Recommended protected secret/certificate management |
| Observability | [Application Insights overview](https://learn.microsoft.com/en-us/azure/azure-monitor/app/app-insights-overview) | Recommended correlated application/agent telemetry |
| Threat protection | [Defender for Cloud overview](https://learn.microsoft.com/en-us/azure/defender-for-cloud/defender-for-cloud-introduction) | Recommended cloud posture/workload protection |
| Agents | [Microsoft Copilot Studio overview](https://learn.microsoft.com/en-us/microsoft-copilot-studio/fundamentals-what-is-copilot-studio) | Future conversational agents and agent flows |
| Agent governance | [Microsoft Agent 365 documentation](https://learn.microsoft.com/en-us/microsoft-agent-365/) | Future agent management, governance and observability |
| API tools/MCP | [Expose REST APIs as MCP servers](https://learn.microsoft.com/en-us/azure/api-management/export-rest-mcp-server) | Future selective exposure of Visitors API operations |
| AI traffic governance | [AI Gateway overview](https://learn.microsoft.com/en-us/azure/ai-gateway/overview) | Future model traffic, quotas and governance |
| Models/agents | [What is Microsoft Foundry?](https://learn.microsoft.com/en-us/azure/foundry/what-is-foundry) | Future managed models and agent services |
| Content safety | [Azure AI Content Safety overview](https://learn.microsoft.com/en-us/azure/ai-services/content-safety/overview) | Future content-risk detection; not a substitute for authorization/privacy controls |.
