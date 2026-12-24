# Community Check-In frontend

Responsive Ionic 8 / Angular 20 standalone application. All data comes from the live API; the frontend does not generate or mock records.

## Run

```powershell
cd frontend
npm install
npm run dev
```

Production build: `npm run build`. Output: `dist\browser`.

Use Node `>=22.12 <25`; CI and production use Node 24. Local Node 26 may build but is outside the supported runtime range.

The development UI runs at `http://localhost:4200`. `proxy.conf.json` forwards `/api/**` to the live backend at `http://localhost:8000`, preserving the browser's Origin (`changeOrigin: false`); it does not simulate backend data. Start the backend separately with `PUBLIC_ORIGIN=http://localhost:4200` and cookie Secure disabled for local HTTP only. Keep Secure cookies enabled for production HTTPS. Use the localhost URL, rather than a LAN IP, so the Origin matches the backend configuration.

## Production Web App

```powershell
npm run build
$env:API_URL = "https://your-api-web-app.azurewebsites.net"
$env:PORT = "8080"
npm start
```

`server.cjs` uses only Node built-ins: it serves `dist\browser`, falls back to `index.html` for application routes including `/kiosk/:token`, and proxies `/api/*` to the fixed HTTPS `API_URL` origin. `API_URL` is required and must not contain a path, credentials, query, or fragment. `PORT` defaults to 8080.

The proxy allows 60 seconds of upstream inactivity for OTP delivery. Upstream and unexpected file I/O failures are logged using operation labels and safe error codes only, without URLs, tokens, or error messages; normal client disconnects are ignored.

Deploy `dist\browser`, `server.cjs`, `package.json`, and `package-lock.json` together to the **UI Web App**, separately from the API Web App. Both Web Apps may share the same B1 App Service plan without sharing deployments. Set the API's `PUBLIC_ORIGIN` to the UI's HTTPS origin. Browser requests remain same-origin; the server preserves the browser's `Origin`, cookies, and upstream `Set-Cookie`. The backend must issue host-only cookies suitable for this proxy (not cookies restricted to the API Web App domain). No server runtime packages or `node_modules` are needed; Angular packages are dev dependencies used to build the frontend.

Validate with `node --check server.cjs` and, after building, `npm run test:server`.

## Workflows

### Demo data (administrators only)

On the dashboard, **Load demo data** loads the backend's generated dataset for 10 real California food assistance sites, fictional registered visitors, and historical visits. The demo card shows loaded/available counts and the historical UTC date range; use that range in Reports. Real site details do not make the synthetic attendance real: it is demonstration data, not organizational performance. Sites have a distinct **Demo** badge alongside their active/inactive status.

**Clear demo data** asks for confirmation before permanently removing only tagged demo sites and all their child visitors, sessions, and visits. Staff and untagged real data are retained. The dashboard refreshes after loading or clearing. Errors from the server appear on the page. Managers neither see the controls nor request demo status.

These controls use live `/api/demo`, `/api/demo/load`, and `/api/demo/clear` endpoints; the backend must provide them and enforce administrator access. Reports and CSV exports warn when results include demo sites (by dataset metadata or the `[DEMO CA]` name prefix); existing authorization scopes and filters are unchanged.

### Everyday workflows

- Staff request an emailed one-time code and verify it. Admins manage sites, staff, and multiple manager assignments; managers see sites authorized by the server.
- A site workspace provides visitor maintenance, Excel template download/import, weekly local-time schedules, and session activation/closure. Managers can view schedules; only administrators can edit them.
- Activate a session before opening its public kiosk. **Open kiosk first logs staff out on the server**, clearing the privileged cookie before navigation. Direct kiosk entry also logs out any staff cookie before loading visitor data (logout must be idempotent for anonymous users). The kiosk clears staff identity from frontend memory, hides all staff navigation, searches registered visitors, and checks them in without visitor authentication. Success resets after one second while retaining the counter and route. Staff must sign in again to manage/close the session. Reactivation retains the same daily session ID and visit counts but rotates its token, revoking the previous kiosk URL; open the newly returned kiosk URL. HTTP 410 closes the kiosk and clears results.
- Reports provide date/site filters, daily and site charts, site totals, paginated visit history, and CSV export of returned records (maximum 1,000).

API calls use `/api` and `credentials: include`. FastAPI `detail` errors and connection failures are displayed. The backend remains responsible for authentication cookies, authorization/role scope, session validity, duplicate check-ins, validation, import parsing, soft deletion, and OTP delivery. No credentials or authentication tokens are persisted by the frontend.

Schedules use Monday=0 through Sunday=6. Hours are interpreted in each site's IANA time zone; overnight intervals are not supported by this editor. Report date boundaries are UTC dates on the backend; timestamps are displayed in the browser's local time zone. OTP verification is limited to five attempts by the backend, and the UI enforces a 60-second resend cooldown.
