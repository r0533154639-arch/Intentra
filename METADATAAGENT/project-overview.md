# Intentra — project overview

## Purpose

Intentra is an accessibility product for operating a computer with gaze and
hand gestures. It combines a Windows desktop application with a web account
and device-management experience and a backend API.

## Main components

- **Desktop (`desktop/`)** — Python application for camera input, gaze
  estimation, gesture recognition, cursor control, local settings, and
  signed application updates.
- **Web (`web/`)** — React and TypeScript application for registration,
  login, account settings, and paired-device management.
- **Backend (`server/`)** — FastAPI service for authentication, user and
  settings APIs, device pairing, and desktop update manifests.
- **Infrastructure (`infrastructure/`)** — Docker Compose configuration for
  local development. No Google Cloud load-balancer Terraform was found during
  the December 31, 2026 repository check.

## Product behavior

- Gaze controls cursor position; hand gestures trigger actions.
- The documented gesture mapping is: short pinch for click, two quick pinches
  for double click, long stationary pinch for right click, gradual pinch
  movement for precise scrolling, and a fast wrist movement followed by
  release for fast scrolling.
- A desktop installation is paired through the web app using a one-time code.
  Paired devices can synchronize account settings and keep per-device gaze
  calibration.
- Desktop update packages use signed manifests, separate `stable` and `test`
  channels, and recovery/rollback support.

## Production context

The project owner identified Google Cloud project `intentra-515018`, Cloud Run
service `intentra-service` in `me-west1`, and MongoDB Atlas as the existing
production database provider. Treat production secrets and environment
variables as managed configuration: preserve them and never record their
values in project notes.

The intended domain, DNS provider, and final web/API hostnames have not been
confirmed in the repository or in the latest infrastructure check. Do not
assume a domain or change production URLs without confirming the target.

## Documentation references

- [Repository README](../README.md) — setup and component details.
- [Architecture overview](../docs/architecture.md).
- [Desktop packaging](../docs/desktop-packaging.md).
- [Update signing and rotation](../docs/updates.md).
- [December 16 handoff and historical test results](../docs/session-summary-2026-12-16.md).
