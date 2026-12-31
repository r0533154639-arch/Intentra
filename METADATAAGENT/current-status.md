# Intentra — current status

**Last checked:** December 31, 2026  
**Scope:** repository inspection and read-only Google Cloud CLI checks in the
current session.

## Working or implemented

### Application

- The repository contains desktop, web, and FastAPI backend applications.
- The web source includes registration, login, account, and device-management
  flows. The backend includes authentication, settings, device, and update API
  routes.
- The desktop project includes gaze/gesture control, device pairing,
  settings synchronization, and signed-update/recovery code.
- The project owner reports that the deployed frontend and backend are
  operational and MongoDB Atlas is configured. Those behaviors were not
  independently exercised in this session.

### Google Cloud

- The active `gcloud` project was `intentra-515018`.
- A read-only `gcloud run services describe` check found Cloud Run service
  `intentra-service` in `me-west1` with a healthy/ready condition and URL:
  `https://intentra-service-4t3qv7mvka-zf.a.run.app`
- No deployment or configuration change was made.

## Not verified

- Login, registration, device pairing, settings synchronization, and other
  production user journeys were not tested during this session.
- The frontend's live deployment, current API target, backend CORS settings,
  secret configuration, and MongoDB connectivity were not inspected.
- Existing load-balancer, certificate, DNS-zone, or domain-mapping resources
  could not be inventoried: the Compute Engine and Cloud DNS APIs were disabled
  in the project, so their read-only list commands were rejected.
- No custom domain, HTTPS certificate, DNS resolution, or load-balancer route
  was verified.

## Historical test snapshot

The following results are from
[docs/session-summary-2026-12-16.md](../docs/session-summary-2026-12-16.md);
they are not fresh test results and may no longer describe the current code:

- Web production build passed; the summary also records a later targeted Vite
  upgrade and a successful build with Vite 6.4.6.
- Desktop suite: 70 passed and 1 failed; the reported failure was the
  double-pinch/double-click test.
- Focused desktop update, signing, model, rollback, and migration tests: 62
  passed.
- Server test collection failed on `ModuleNotFoundError: app.paths`; API tests
  could not connect to a local MongoDB test instance.
- The summary recorded dependency audit findings and Python environment
  dependency inconsistencies. Re-run current checks before treating these as
  unresolved or fixed.

## Configuration discrepancy to resolve

`web/cloudbuild.yaml` currently embeds
`https://intentra-service-413439870379.me-west1.run.app` as
`VITE_API_BASE_URL`. This differs from the URL returned by the read-only Cloud
Run service description above. The deployed frontend's actual build-time API
URL is unknown. Confirm which service/URL is authoritative before changing
Cloud Build configuration or deploying.

## Repository state observed

The worktree had pre-existing untracked build output and
`generate_update_keys.py` when checked. These were not created or modified as
part of this documentation update.
