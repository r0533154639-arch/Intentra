# Intentra Submission Package

## Required package contents

| Item | Location | Status |
|---|---|---|
| PROJECT_INFO | `PROJECT_INFO.md` | Prepared |
| Desktop EXE or installer | Existing root EXE: `Intentra-Setup.exe` | Read-only existing file; execution/build provenance not verified |
| Assignment Docker Compose | `docker-compose.assignment.yml` | Prepared; standalone runtime partially verified |
| Installation instructions | `docs/desktop-packaging.md` | Available |
| Execution instructions | `README.md` | Available |
| Assignment documentation | `docs/submission-package.md` | Available |

## Desktop package

- Do not rebuild or replace the existing `Intentra-Setup.exe`.
- The existing file is 129,665,693 bytes and reports product version 1.0.0.
- A clean Windows run is required to verify installation and standalone execution.
- Python 3.12 64-bit and Inno Setup are required only for a later rebuild that receives explicit approval.

## Docker package

- Use `docker-compose.assignment.yml` for assignment deployment.
- Required `.env` values:
  - `JWT_SECRET_KEY`
  - `MONGODB_DB_NAME`
  - `VITE_API_BASE_URL`
- Do not include `.env`, private keys, or certificates in the submission archive.
- A named persistent MongoDB volume is included.

## Remaining manual items

1. Confirm project member names and add them to `PROJECT_INFO.md`.
2. Verify the existing installer on Windows without modifying it.
3. Confirm GHCR package-read credentials.
4. Build/publish a replacement installer only with explicit approval.
5. Complete final regression and deployment evidence.
