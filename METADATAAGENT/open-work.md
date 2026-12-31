# Intentra — open work, issues, and blockers

**Status date:** December 31, 2026

## Domain, HTTPS, and load balancer

- [ ] Choose and confirm the custom domain and registrar/DNS provider. No
  domain name was supplied or discovered in the checked repository files.
- [ ] Do not purchase a domain without explicit approval.
- [ ] Estimate recurring costs for the proposed external Application Load
  Balancer, static IP, DNS, and any other required resources. Obtain approval
  before creating resources with significant or recurring costs.
- [ ] Enable or obtain access to the Google Cloud Compute Engine and Cloud DNS
  APIs as needed. They were disabled during the latest check, preventing
  inventory and configuration commands.
- [ ] Inventory existing GCP resources and permissions once the APIs are
  available; reuse resources where possible and preserve the existing Cloud
  Run service, production secrets, and MongoDB data.
- [ ] Decide whether the frontend and API should use one host/path-based
  frontend load balancer or separate hostnames. Confirm the current deployed
  frontend architecture and the authoritative backend URL first.
- [ ] Design and configure the external Application Load Balancer to route to
  the existing Cloud Run service, attach a Google-managed certificate, and
  configure DNS records.
- [ ] Confirm frontend API URL, backend CORS allowed origins, and HTTPS
  behavior for the selected hostnames. Preserve existing production
  environment variables and secrets.
- [ ] After approval and configuration, deploy in a controlled way and verify
  DNS, certificate provisioning, HTTPS, load-balancer routing, the original
  Cloud Run URL, and application user journeys including login and
  authentication.

## Immediate configuration question

The API URL in `web/cloudbuild.yaml`
(`intentra-service-413439870379.me-west1.run.app`) differs from the URL
currently reported for `intentra-service`
(`intentra-service-4t3qv7mvka-zf.a.run.app`). Determine whether this is an old
URL, another service, or intentional before editing it or shipping a new
frontend build.

## Application and release checks

The December 16, 2026 handoff documented the following issues. They need a
fresh check against the current branch before work is scheduled:

- Desktop gesture test `test_two_short_pinches_produce_one_double_click`
  failed in the recorded full suite.
- Server test collection failed to import `app.paths`; API tests lacked a
  local test MongoDB.
- The recorded Python environments had dependency inconsistencies.
- npm audit findings included React Router advisories; the handoff documents
  a subsequent focused Vite/esbuild upgrade but does not establish that all
  dependency advisories were resolved.
- A production desktop build still depended on valid channel configuration,
  public signing key, protected private signing key, and Inno Setup 6 in the
  earlier handoff. Recheck before building or publishing a release.

## Safety and deployment constraints

- Do not delete or replace the existing Cloud Run service, MongoDB data, or
  production secrets.
- Never copy secret values or private signing keys into this folder, source
  control, build logs, or chat.
- Do not deploy a changed frontend/API configuration until the hostnames and
  target API endpoint have been confirmed.
- The latest infrastructure commands were read-only. Compute/DNS inventory
  failed because those APIs were disabled; no Google Cloud resources were
  created by that check.
