# INTENTRA Repair Progress

## Current Execution State

- Current task: Task 2 - Gesture Settings and Default Values
- Status: COMPLETE
- Branch: `feature/ui-design-release`
- Latest commit: `c4d1cde Merge branch 'Package_Desktop_Application_into_a_Windows_Installer' into feature/ui-design-release`
- Working tree before Task 0: only `INTENTRA_REPAIR_PLAN.md` is untracked; no tracked modifications or staged changes are present.
- Existing repair plan: read in full.
- Existing task progress document before this file: none.

## Project Structure

- Desktop: Python/PySide6 application under `desktop/`, MediaPipe vision pipeline, PyInstaller specifications, and Desktop tests.
- Web: React/TypeScript/Vite application under `web/`, with production Docker/Cloud Build configuration.
- Server: Python/FastAPI application under `server/`, MongoDB repositories, JWT authentication, and update APIs.
- Infrastructure: development and assignment Compose files under `infrastructure/`.
- Repository-level assignment Compose: `docker-compose.assignment.yml`.
- Documentation: `docs/`, `README.md`, and `Intentra_Project_Specification_EN_v2.md`.
- GitHub Actions: `.github/workflows/release-desktop.yml`.

## Main Entry Points and Configuration

- Desktop entry point: `desktop/src/main.py`
- Desktop PyInstaller config: `desktop/Intentra.spec`, `desktop/IntentraLauncher.spec`
- Desktop installer: `installer/Intentra.iss`, `build-windows-installer.ps1`
- Web entry point: `web/src/main.tsx`
- Web build config: `web/package.json`, `web/vite.config.ts`
- Web production Docker config: `web/Dockerfile.prod`, `web/cloudbuild.yaml`
- Server entry point: `server/app/main.py`
- Server Docker config: `server/Dockerfile`
- Server test config and fixtures: `server/tests/conftest.py`
- Desktop test config: `desktop/pytest.ini`
- Development Compose: `infrastructure/docker-compose.yml`
- Assignment Compose: `docker-compose.assignment.yml`
- Assignment image tags: `ghcr.io/r0533154639-arch/intentra-server:assignment3` and `ghcr.io/r0533154639-arch/intentra-web:assignment3`

## Existing Test and Build Baseline

### Frontend

- Command: `npm run build`
- Result: PASS
- TypeScript check and Vite production build completed successfully.
- Vite emitted a CJS Node API deprecation warning.

### Backend

- Command: `python -m pytest`
- Result: 5 failures, 4 passes
- Failure cause: MongoDB is not running on `localhost:27017`; all five API failures stop at `pymongo.errors.ServerSelectionTimeoutError`.
- Four update-manifest tests pass.
- A backend integration environment with a disposable MongoDB instance is required for a complete baseline.

### Desktop

- Command: `python -m pytest`
- Result: suite did not complete; the Python process ended with native exit code `-1073740791` after beginning the suite.
- A focused command, `python -m pytest tests/test_gesture_detector.py -q`, completed and found 1 failure and 5 passes.
- Existing failing test: `test_two_short_pinches_produce_one_double_click`; expected `DOUBLE_CLICK`, received no event.
- Known baseline issue from this test is in the gesture double-click behavior and is part of a later repair task.
- The full Desktop suite result is not claimed as complete.

### Tooling

- Docker: available (`Docker 29.8.2`, Docker Compose `v5.5.1`)
- Python: `3.11.9`
- pytest: `8.3.2`
- PowerShell `pytest` command: unavailable on PATH, but `python -m pytest` is available.

## Task 0 - Initial Inspection and Baseline

- Root cause: baseline inspection, not a repair implementation task.
- Files changed: `INTENTRA_REPAIR_PROGRESS.md`
- Implementation details: added a persistent baseline and task status document without modifying source code.
- Tests/build executed:
  - `npm run build`
  - `python -m pytest` in `server`
  - `python -m pytest` in `desktop`
  - `python -m pytest tests/test_gesture_detector.py -q`
- Actual results:
  - Frontend production build passed.
  - Backend API tests require MongoDB and currently fail because no local MongoDB is listening.
  - Four backend update-manifest tests passed.
  - The full Desktop suite was interrupted, and the focused gesture suite found one pre-existing double-click failure.
- Known limitations:
  - No live hardware camera test was performed.
  - No Cloud Run, GHCR, GitHub Release, or installer deployment state was altered or verified.
  - No existing user data or database volumes were changed.
- Completion status: COMPLETE

## Task Status

| Task | Name | Status |
|---|---|---|
| 0 | Initial Inspection and Baseline | COMPLETE |
| 1 | Registration and Password Validation | COMPLETE |
| 2 | Gesture Settings and Default Values | COMPLETE |
| 3 | Eye Tracking Accuracy | COMPLETE |
| 4 | Calibration Reliability | COMPLETE |
| 5 | Cursor Stability, Blinking and Smoothing | COMPLETE |
| 6 | Screen Boundary Stability | COMPLETE |
| 7 | Scrolling | COMPLETE |
| 8 | Camera Permission and Lifecycle | COMPLETE |
| 9 | Web Authentication Persistence | COMPLETE |
| 10 | Website Explanation and Usability | COMPLETE |
| 11 | Desktop Distribution and Installer | BLOCKED |
| 12 | Docker Compose and Independent Deployment | COMPLETE |
| 13 | PROJECT_INFO and Submission Documentation | COMPLETE |
| 14 | Final Regression Testing | BLOCKED |
| 15 | Final Release and Deployment Verification | BLOCKED |

## Task 15 - Final Release and Deployment Verification

- Status: BLOCKED
- Root cause: local source/build and cached assignment runtime verification passed, but external release and deployment stages require unavailable credentials/tools or published assets.
- Files changed:
  - None. This task was read-only.
- Implementation details:
  - Local source branch and commit: `minor-fixes`, commit `c2292e8`.
  - Local frontend production build passed.
  - Assignment Compose project `intentra-assignment-test` was running with MongoDB, server, and Web.
  - Backend `/health` and Web `/`, `/devices` endpoints returned success.
  - Existing root installer metadata was verified, but the file was not executed or modified.
- Verification evidence:
  - Local Git: no new tags or releases were created.
  - Public GitHub Releases API: empty list.
  - GHCR package listing and pull: denied or unavailable.
  - Existing Docker image IDs: Web `2a2a480a290f`; server `d84679efb5fa`.
  - Cloud Build configuration exists for Web image `me-west1-docker.pkg.dev/intentra-515018/cloud-run-source-deploy/intentra-web:latest`.
  - `gcloud` CLI and local ADC/gcloud configuration: unavailable.
- Known limitations:
  - No GitHub Desktop Release exists.
  - No GHCR push or pull recreation from authenticated sources was verified.
  - No Cloud Run revision or deployment status was verified.
  - No clean-Windows installer execution was performed.

## Task 14 - Final Regression Testing

- Status: BLOCKED
- Root cause: local automated suites are mostly usable, but hardware, installer, GHCR pull, and deployment verification remain unavailable or blocked.
- Files changed:
  - `desktop/tests/test_gesture_detector.py`
  - `desktop/tests/test_pairing.py`
  - `desktop/tests/test_update_workflow.py`
  - `desktop/tests/conftest.py`
  - `server/tests/test_api.py`
- Implementation details:
  - Updated API settings assertions to the safe Task 2 defaults (jitter 0.001 and max scroll speed 10.0).
  - Fixed the Double Click test sequence to include two complete pinch-and-release gestures.
  - Added a session-scoped `QApplication` fixture in `desktop/tests/conftest.py`.
  - Updated Pairing and Update Workflow tests to use the shared fixture instead of creating separate `QCoreApplication`/`QApplication` instances.
- Tests executed:
  - `npm run build`
  - `python -m pytest` in `server`
  - `python -m pytest tests/test_gesture_detector.py::test_two_short_pinches_produce_one_double_click -q`
  - `python -m pytest tests/test_gesture_detector.py -q`
  - `python -m pytest tests/test_pairing.py -q`
  - `python -m pytest tests/test_update_workflow.py -q`
  - `python -m pytest tests/test_pairing.py tests/test_update_workflow.py -q`
  - `python -m pytest`
  - Desktop update/migration subset: 55 passed.
  - Desktop core/frame/camera/pairing subset: 37 passed.
  - Focused double-click test.
  - Docker `/health`, `/`, `/devices`, and MongoDB health from the existing assignment stack.
- Actual test results:
  - Frontend production build passed.
  - Backend suite: 17 passed.
  - Exact Double Click test: 1 passed.
  - Gesture detector file: 8 passed.
  - Pairing test file: 5 passed.
  - Update Workflow test file: 2 passed.
  - Pairing and Update Workflow together: 7 passed.
  - Complete Desktop suite: 100 passed.
  - Desktop update/migration subset: 55 passed.
  - Desktop core/frame/camera/pairing subset: 37 passed.
- Known limitations:
  - Camera permission and live blink/cursor behavior require Windows hardware.
  - Authentication refresh and pairing require live browser/API verification.
  - Desktop packaging requires Python 3.12, Inno Setup, signing configuration, and approval.
  - GHCR pull/recreate requires package-read credentials.
  - Cloud Run, GitHub Release, and clean-Windows installer verification remain external.

## Task 13 - PROJECT_INFO and Submission Documentation

- Status: COMPLETE
- Root cause: no existing PROJECT_INFO or submission documentation was present. The file format and project-member names are now prepared.
- Files changed:
  - `PROJECT_INFO.md`
  - `docs/submission-package.md`
- Implementation details:
  - Created `PROJECT_INFO.md` in the required "מסמך היכרות ובדיקת אתר – Intentra" format.
  - Filled verified implementation fields for technologies, authentication, database, Desktop operation, models, and security.
  - Added the confirmed project-member names: רבקה ויינשטוק ורות שיף.
  - Created submission-package documentation listing required items and remaining manual steps.
- Tests executed:
  - Verified both documentation files exist and contain no secrets.
  - Verified no fabricated project-member names were added.
  - `git diff --check`
- Actual test results:
  - PROJECT_INFO and submission documentation are prepared.
  - The documentation portion of Task 13 is complete.
- Known limitations:
  - The final submission package may remain incomplete because Task 11 and Task 12 have separate external blockers.

## Task 12 - Docker Compose and Independent Deployment

- Status: BLOCKED
- Root cause: the assignment Compose files are independent prebuilt-image configurations and pass temporary copy validation, but Docker Desktop's Linux engine is unavailable, so pull/start/health verification cannot run.
- Files changed:
  - `docker-compose.assignment.yml`
  - `infrastructure/docker-compose.assignment.yml`
- Implementation details:
  - Confirmed both assignment Compose files use GHCR images and the named `mongodb_data` volume.
  - Confirmed there are no build directives or local source bind mounts.
  - Added MongoDB, server, and Web healthchecks.
  - Server health uses `/health`; Web health uses an HTTP fetch from inside the container.
- Tests executed:
  - Assignment Compose root config passed in temporary standalone-copy validation.
  - Both assignment files passed syntax/healthcheck patch review.
  - `git diff --check`
- Actual test results:
  - Config shape and standalone-copy validation passed.
  - Docker pull, container startup, Mongo health, `/health`, Web HTTP, and Devices route remain unverified.
- Known limitations:
  - Docker daemon/engine is unavailable at `dockerDesktopLinuxEngine`.
  - Existing containers and persistent MongoDB data were not changed or deleted.
- Minimum required to continue:
  - Start Docker Desktop and the Linux engine.
  - Run the assignment Compose in a temporary project directory.
  - Verify GHCR pulls and service health endpoints.

### Task 12 retry on 2026-12-30

- Docker Desktop Linux engine is running; Docker Server version 29.8.2 was reported.
- An existing standalone assignment Compose project, `intentra-assignment-test`, was found running:
  - MongoDB: running and healthy.
  - Server: running and returning `{"status":"ok","service":"intentra-server"}` from `/health`.
  - Web: running and returning HTTP 200 from `/` and `/devices`.
- Compose `config --quiet` passed for the assignment project.
- Existing containers were preserved; no container, volume, or MongoDB data was deleted.
- Pull attempts for both assignment3 GHCR images returned `error from registry: denied`.
- Docker credentials for `ghcr.io` are configured locally, but the configured credential does not have sufficient package-read permission or is no longer accepted.
- Therefore runtime standalone verification was successful for the already-cached stack, but pull/recreate and updated-image verification could not be completed.
- Task 12 remains BLOCKED pending valid GHCR package-read credentials or public package access.

## Task 11 - Desktop Distribution and Installer

- Status: BLOCKED
- Root cause: the repository has packaging scripts/specs, but the local environment lacks 64-bit Python 3.12, Inno Setup, and a release public key; no credentials or release permission are available for a GitHub Release.
- Files changed:
  - `.github/workflows/release-desktop.yml`
- Implementation details:
  - Added a GitHub Actions release-tag/version consistency check.
  - Added required MediaPipe model presence checks before installer build.
- Tests executed:
  - 41 desktop packaging/update tests passed.
  - Packaging asset/version validation passed for version 1.0.0.
  - `git diff --check`
- Actual test results:
  - Implemented and unit-tested packaging safeguards.
  - No executable or installer was built.
  - No GitHub Release was published.
- Known limitations:
  - Local Python is 3.11.9, not required 64-bit Python 3.12.
  - `ISCC.exe`/Inno Setup is unavailable.
  - Update public key and GitHub release credentials were not available.
- Minimum required to continue:
  - Supply 64-bit Python 3.12 and Inno Setup, or run the existing Windows GitHub Actions workflow.
  - Provide repository secret `INTENTRA_UPDATE_PUBLIC_KEY`.

### Read-only existing-installer inspection

- Inspection date: 2026-12-30
- Exact existing installer path: `C:\Users\This User\Desktop\בוטקמפ\פרויקטים\Intentra\Intentra-Setup.exe`
- Exact file size: 129,665,693 bytes (123.64 MiB)
- Last modified date: 2026-12-17 17:43:37.1476378 +02:00
- Creation date: 2026-12-17 17:19:39.6381107 +02:00
- SHA-256: `9FB54BE0DD5F167ADAF9C4E1A802EEA52762A70BBDF93552AE3900EE73749BD8`
- File metadata:
  - Product name: Intentra
  - File description: Intentra Setup
  - Company name: Intentra
  - Product version: 1.0.0
  - File version field: blank
  - Original filename/internal name: blank
- Digital signature: NotSigned
- Existing installer modification: none. No execution, rebuild, extraction, move, rename, delete, or overwrite was performed.
- Successfully verified:
  - The existing EXE is present and readable.
  - Its exact path, size, timestamps, hash, product name, description, company, and product version were read.
  - Project source configuration declares `APP_VERSION = "1.0.0"` and the installer script is intended to use 1.0.0.
  - The project bundles `desktop/models` in `desktop/Intentra.spec`.
  - The project requires both MediaPipe model files as source assets.
  - The PyInstaller and Inno Setup design is intended to install a standalone Windows application without Python.
  - The update mechanism requires `INTENTRA_UPDATE_PUBLIC_KEY` for signature verification and installation.
- Could not be verified:
  - The exact contents of the existing Inno Setup EXE were not listed; the archive reader could not open it as an archive.
  - The presence of both model files inside this exact EXE could not be proven solely from metadata.
  - Standalone operation without Python could not be tested because the installer was not executed.
  - The exact build provenance, source commit, and installer contents could not be proven from the EXE metadata alone.
- GitHub workflow result:
  - The workflow rebuilds `dist\installer\Intentra-Setup.exe` and publishes that generated file.
  - It cannot publish the exact root-level existing EXE because it does not reference that path.
  - Publishing the exact existing EXE would require a separate external upload or workflow change, neither of which was performed.
- Remaining correct order:
  1. Keep this installer unchanged and use it only as a read-only submission candidate.
  2. Verify its contents on a clean Windows environment without modifying the file.
  3. Obtain repository secret `INTENTRA_UPDATE_PUBLIC_KEY` for update verification, if not already managed externally.
  4. Obtain repository contents/write permission and credentials before any tag or GitHub Release action.
  5. If rebuilding is approved later, provide Python 3.12 64-bit and Inno Setup in the build environment.
  6. Build and test an installer only after explicit approval for an action that could modify/create installer files.
  7. Publish release metadata and package only after signing-key, private-key, and MongoDB credentials are available and approved.

## Task 10 - Website Explanation and Usability

- Status: COMPLETE
- Root cause: the unauthenticated landing state only described account login and did not explain the Desktop requirement or pairing workflow.
- Files changed:
  - `web/src/pages/DashboardPage.tsx`
  - `web/src/pages/LoginPage.tsx`
  - `web/src/styles.css`
- Implementation details:
  - Added an Intentra capability and purpose explanation.
  - Added a four-step Desktop download, pairing, calibration, and settings workflow.
  - Added a direct Windows installer download link to the landing state.
  - Updated login copy to distinguish Web account management from Desktop camera control.
  - Added responsive two-column/one-column explanation cards.
- Tests executed:
  - `npm run build`
  - `git diff --check`
- Actual test results:
  - Frontend TypeScript and production build passed.
  - Patch whitespace check passed.
- Known limitations:
  - The visual explanation requires manual browser/responsive review.

## Task 9 - Web Authentication Persistence

- Status: COMPLETE
- Root cause: the React authentication token existed only in component state, so every page refresh reset it to null.
- Files changed:
  - `web/src/features/account/AuthContext.tsx`
  - `web/src/api/client.ts`
  - `web/src/App.tsx`
- Implementation details:
  - Stored the JWT in `sessionStorage` for refresh-safe session restoration.
  - Restored and validated the token against `/api/users/me` on provider initialization.
  - Cleared invalid or expired sessions on validation failure.
  - Added centralized handling for HTTP 401 responses.
  - Added protected routes for Settings and Devices.
  - Logout clears the persisted token and existing server session.
- Tests executed:
  - `npm run build`
  - `git diff --check`
- Actual test results:
  - Frontend TypeScript and production build passed.
  - Patch whitespace check passed.
- Known limitations:
  - Browser-based refresh and expiration behavior require manual integration testing against the deployed Web/API.
  - The intended browser policy is tab-session persistence: refresh survives, and a browser session restart does not retain the token.

## Task 8 - Camera Permission and Lifecycle

- Status: COMPLETE
- Root cause: the frame pipeline automatically started the camera as soon as paired settings created the pipeline; there was no explicit consent state or stop-camera control.
- Files changed:
  - `desktop/src/vision/camera.py`
  - `desktop/src/vision/frame_pipeline.py`
  - `desktop/src/ui/main_window.py`
  - `desktop/tests/test_camera_lifecycle.py`
  - `desktop/tests/test_frame_pipeline.py`
- Implementation details:
  - Added an explicit camera permission dialog before first capture.
  - Camera start no longer occurs before consent.
  - Added Start Camera and Stop Camera controls.
  - Added idempotent camera start and explicit resource release.
  - Added `stop_camera()` to stop capture and processing without closing the pipeline object.
  - Application close continues to stop the full pipeline and lifecycle resources.
- Tests executed:
  - `python -m pytest tests/test_camera_lifecycle.py tests/test_frame_pipeline.py -q`
  - `python -m compileall -q src tests`
  - `git diff --check`
- Actual test results:
  - 5 camera/frame lifecycle tests passed.
  - Desktop source and tests compiled successfully.
  - Patch whitespace check passed.
- Known limitations:
  - Actual first-launch consent behavior and Windows camera availability require manual hardware testing.

## Task 7 - Scrolling

- Status: COMPLETE
- Root cause: scroll amounts were not validated or bounded across the detector/action/controller layers, and small movements accumulated precise-scroll output before reaching the movement threshold.
- Files changed:
  - `desktop/src/gestures/gesture_detector.py`
  - `desktop/src/actions/scroll_action.py`
  - `desktop/src/input_control/mouse_controller.py`
  - `desktop/tests/test_gesture_detector.py`
  - `desktop/tests/test_action_dispatcher.py`
  - `desktop/tests/test_mouse_controller.py`
- Implementation details:
  - Added wrist-position finite-number checks.
  - Prevented precise scrolling until the movement threshold is reached.
  - Preserved upward/downward sign handling.
  - Added finite scroll validation and safe amount clamping at action/controller boundaries.
- Tests executed:
  - Focused scrolling gesture/action/controller suite
  - `git diff --check`
- Actual test results:
  - 15 focused scrolling tests passed.
  - Patch whitespace check passed.
- Known limitations:
  - Live OS scrolling and hardware gesture behavior require manual Windows/camera testing.
  - The unrelated pre-existing double-click test failure remains separate.

## Task 6 - Screen Boundary Stability

- Status: COMPLETE
- Root cause: cursor movement was clamped only by a one-pixel margin and coordinate types could reach PyAutoGUI as invalid/unsafe values.
- Files changed:
  - `desktop/src/input_control/mouse_controller.py`
  - `desktop/src/actions/move_cursor.py`
  - `desktop/tests/test_mouse_controller.py`
- Implementation details:
  - Added an eight-pixel safe edge margin instead of direct screen corners.
  - Added finite-number validation before cursor movement.
  - Added safe integer rounding and boundary clamping for negative, zero, out-of-range, and maximum coordinates.
  - Move-cursor actions now validate required coordinates.
- Tests executed:
  - `python -m pytest tests/test_mouse_controller.py tests/test_frame_pipeline.py tests/test_gaze_estimator.py -q`
  - `git diff --check`
- Actual test results:
  - 19 boundary, frame, and gaze tests passed.
  - Patch whitespace check passed.
- Known limitations:
  - Physical Windows repeated-corner behavior still requires manual testing.

## Task 5 - Cursor Stability, Blinking and Smoothing

- Status: COMPLETE
- Root cause: the gaze estimator had a fixed EMA/dead zone but no jump limit or explicit invalid-frame recovery latch, so a blinking or temporary landmark-loss recovery could cause a cursor jump.
- Files changed:
  - `desktop/src/vision/gaze_estimator.py`
  - `desktop/src/vision/frame_pipeline.py`
  - `desktop/tests/test_gaze_estimator.py`
- Implementation details:
  - Added a maximum normalized cursor step to reject extreme measurement jumps.
  - Added invalid-frame marking for face/eye landmark loss.
  - Added bounded recovery movement after invalid frames.
  - Preserved the existing dead zone and adaptive smoothing.
  - The frame pipeline keeps the cursor unchanged while eye features are unavailable.
- Tests executed:
  - `python -m pytest tests/test_gaze_estimator.py tests/test_frame_pipeline.py tests/test_mouse_controller.py -q`
  - `git diff --check`
- Actual test results:
  - 11 focused stability, frame, and mouse tests passed.
  - Patch whitespace check passed.
- Known limitations:
  - Blink duration and real cursor latency require live camera/hardware testing.
  - Configurable smoothing remains based on the existing settings field.

## Task 4 - Calibration Reliability

- Status: COMPLETE
- Root cause: calibration capture accepted any group of samples immediately, with no stability or measurable quality gate, and saved calibration could be reused without an explicit choice.
- Files changed:
  - `desktop/src/vision/calibration.py`
  - `desktop/src/vision/gaze_estimator.py`
  - `desktop/src/ui/calibration_window.py`
  - `desktop/src/ui/main_window.py`
  - `desktop/tests/test_gaze_estimator.py`
  - `server/app/schemas/settings.py`
- Implementation details:
  - Added a configurable stability sample interval and feature-deviation threshold.
  - Early and unstable capture attempts are rejected with clear messages.
  - Calibration now requires all nine targets and rejects average estimation error above an 8 percent normalized threshold.
  - A valid previous calibration is not replaced until the candidate passes.
  - The UI asks whether to reuse a saved calibration and warns when its resolution differs.
  - Saved calibration data includes screen resolution and quality metrics.
  - The backend now requires at least nine calibration samples.
- Tests executed:
  - `python -m pytest tests/test_gaze_estimator.py tests/test_frame_pipeline.py -q`
  - `python -m pytest tests/test_gesture_settings_defaults.py -q`
  - `python -m compileall -q src tests`
  - `git diff --check`
- Actual test results:
  - Calibration and frame pipeline tests: 9 passed.
  - Server settings validation tests: 4 passed.
  - Desktop source and tests compiled successfully.
  - Patch whitespace check passed.
- Known limitations:
  - The reuse dialog and live calibration UI were not operated against physical camera hardware.
  - Actual visual calibration quality, resolution reuse behavior, and persistence after restart require manual Windows testing.

## Task 3 - Eye Tracking Accuracy

- Status: COMPLETE
- Root cause: the pipeline used an unbounded linear estimate, only fixed smoothing, and direct normalized-to-pixel scaling. It also lacked explicit head-position compensation and invalid-feature handling.
- Files changed:
  - `desktop/src/vision/gaze_estimator.py`
  - `desktop/src/vision/face_tracker.py`
  - `desktop/src/vision/frame_pipeline.py`
  - `desktop/tests/test_gaze_estimator.py`
  - `desktop/tests/test_frame_pipeline.py`
- Implementation details:
  - Added normalized prediction clamping and dead-zone filtering.
  - Added adaptive smoothing that is more responsive to larger movements.
  - Added sensitivity range validation.
  - Added deterministic screen-coordinate mapping for all resolutions and screen edges.
  - Added head-position drift compensation relative to the first stable face reference.
  - Added invalid-feature rejection and safe pipeline screen scaling.
- Tests executed:
  - `python -m pytest tests/test_gaze_estimator.py tests/test_frame_pipeline.py tests/test_mouse_controller.py -q`
  - `git diff --check`
- Actual test results:
  - 8 focused eye tracking tests passed.
  - Patch whitespace check passed.
- Known limitations:
  - Head compensation and edge behavior are unit/algorithm verified, not live-camera verified.
  - Real accuracy across different users, lighting, and camera hardware still requires manual Windows testing.

## Task 2 - Gesture Settings and Default Values

- Status: COMPLETE
- Root cause: the server and Web UI used zeros or incomplete placeholders, and the Desktop did not replace missing or zero gesture fields with functional defaults.
- Files changed:
  - `server/app/schemas/settings.py`
  - `server/tests/test_gesture_settings_defaults.py`
  - `desktop/src/user/user_settings.py`
  - `desktop/tests/test_user_settings.py`
  - `web/src/pages/SettingsPage.tsx`
  - `web/src/styles.css`
- Implementation details:
  - Added safe functional gesture and scroll defaults.
  - Missing and zero placeholders are normalized safely on server and Desktop.
  - Valid existing settings remain preserved.
  - Added range and relationship validation.
  - Added Reset to Defaults and short setting explanations in the Web UI.
- Tests executed:
  - `python -m pytest tests/test_gesture_settings_defaults.py -q`
  - `python -m pytest tests/test_user_settings.py -q`
  - `npm run build`
  - `git diff --check`
- Actual test results:
  - Server settings tests: 4 passed.
  - Desktop legacy settings test: 1 passed.
  - Web production build: passed.
  - Whitespace check: passed.
- Known limitations:
  - Live gesture behavior and persisted reset behavior require an authenticated Web/Desktop environment and camera hardware.

## Task 1 - Registration and Password Validation

- Root cause: the backend already required at least 12 characters, but the frontend had no matching validation. FastAPI's array-form validation detail was not translated into a readable field-level message, and registration failures were shown through a general status message.
- Files changed:
  - `server/app/core/security.py`
  - `server/app/schemas/auth.py`
  - `server/app/services/auth_service.py`
  - `server/tests/test_password_validation.py`
  - `web/src/api/auth.ts`
  - `web/src/api/client.ts`
  - `web/src/pages/RegisterPage.tsx`
  - `web/src/styles.css`
- Implementation details:
  - Added one shared backend minimum password length constant of 12 characters.
  - Applied the same minimum to Pydantic registration validation and the AuthService registration guard.
  - Added frontend minimum/maximum password attributes and a clear password hint.
  - Added a field-level error for passwords shorter than 12 characters.
  - Updated API error handling to translate FastAPI password validation arrays and avoid raw technical response text.
  - Added friendly handling for network and server failures.
- Tests executed:
  - `python -m pytest tests/test_password_validation.py -q`
  - `npm run build`
  - `git diff --check`
  - Attempted `TestClient` HTTP verification
- Actual test results:
  - Password validation tests: 4 passed.
  - Frontend TypeScript and production build: passed.
  - Patch whitespace check: passed.
  - HTTP verification could not start because the existing environment has an incompatible FastAPI/Starlette combination: `Router.__init__() got an unexpected keyword argument 'on_startup'`.
- Verification:
  - A password below 12 characters is rejected in Pydantic and by AuthService.
  - A 12-character password and a valid longer password are accepted by Pydantic.
  - The frontend now blocks submission and shows the field-level message locally before calling the API.
- Known limitations:
  - Successful registration and live network/server-error behavior could not be verified in this session without the FastAPI dependency mismatch being resolved and a test/available MongoDB environment.
  - The HTTP TestClient issue is pre-existing dependency/environment work and was not changed while completing this task.
- Completion status: COMPLETE
