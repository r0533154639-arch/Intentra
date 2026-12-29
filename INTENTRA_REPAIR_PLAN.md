# INTENTRA — Complete Repair, Improvement and Submission Plan

## 1. Project Overview

Intentra is an accessibility system that enables users to control their computers through eye gaze and hand gestures.

The project consists of:

- Desktop: Python, PySide6, MediaPipe Face Landmarker, MediaPipe Hand Landmarker and PyAutoGUI.
- Web: React, TypeScript and Vite.
- Backend: Python FastAPI.
- Database: MongoDB.
- Deployment: Docker Compose, GitHub Container Registry (GHCR), and Google Cloud Run.
- Desktop distribution: PyInstaller and GitHub Releases.

The system includes user registration, authentication, device management, device pairing, eye tracking, gesture recognition, cursor control, and scrolling.

The existing project architecture and communication mechanisms must be preserved.

## 2. General Development Rules

1. Inspect the existing implementation before changing code.
2. Preserve the current architecture and project structure.
3. Do not rewrite working components unnecessarily.
4. Do not introduce a new pairing or authentication mechanism.
5. Do not remove existing functionality.
6. Do not introduce unrelated dependencies.
7. Preserve compatibility between Desktop, Web, Backend, and MongoDB.
8. Reuse existing configuration mechanisms.
9. Do not use arbitrary default values without understanding their effect.
10. Do not expose credentials, tokens, passwords, private keys, or environment variables.
11. Never include NetFree certificates or private certificates in Docker images, GitHub repositories, or release packages.
12. Do not delete existing database volumes or user data.
13. Do not claim a feature is fixed without testing it.
14. Add or update tests for every significant change.
15. Keep development Docker configuration separate from assignment Docker configuration.
16. Maintain responsive Web design.
17. Keep user-facing text clear and consistent.
18. Work incrementally and avoid changing several unrelated subsystems simultaneously.

## 3. Task 0 — Initial Inspection and Baseline

Before making any changes:

- Inspect the complete project structure.
- Inspect Desktop, Web, Server, infrastructure, Docker, tests, documentation, and GitHub Actions.
- Identify the current Git branch and working-tree changes.
- Do not overwrite or discard existing user modifications.
- Identify all existing tests and their current status.
- Run the existing frontend build.
- Run the existing backend tests.
- Run the existing Desktop tests.
- Record existing failures separately from failures introduced later.

Create a baseline report containing:

- Project structure.
- Main application entry points.
- Relevant configuration files.
- Existing test results.
- Existing build results.
- Current Desktop release configuration.
- Current Docker images and Compose configurations.
- Current Cloud Run configuration, if accessible.

Do not start implementing fixes until the baseline report is complete.

## 4. Task 1 — Registration and Password Validation

### Reported problem

When a user enters a password that is too short, registration fails and the application displays a raw technical error instead of a readable message.

### Requirements

- Inspect frontend password validation.
- Inspect backend password validation.
- Identify the actual password requirements.
- Make frontend and backend validation consistent.
- Display a clear error message near the password field.
- Handle FastAPI validation responses correctly.
- Avoid displaying raw technical exceptions.
- Preserve the existing registration and authentication flow.

Example:

"Password must be at least 8 characters long."

Use the actual requirements defined by the existing backend.

### Tests

- Password below minimum length.
- Password at minimum length.
- Valid password.
- Invalid registration response.
- Network/server errors.
- Successful registration.

## 5. Task 2 — Gesture Settings and Default Values

### Reported problem

Most gesture settings start at zero, and the user receives no suggested values.

### Requirements

- Inspect every gesture configuration parameter.
- Identify the meaning and valid range of each parameter.
- Identify parameters for which zero is invalid or ineffective.
- Define suitable default values based on the existing algorithms.
- Ensure defaults are applied for new users.
- Ensure missing configuration fields receive safe defaults.
- Preserve existing saved user settings.
- Add a Reset to Defaults option.
- Add short explanations for settings.
- Ensure settings are persisted correctly.

### Tests

- New installation defaults.
- Missing configuration fields.
- Existing saved settings.
- Reset to Defaults.
- Validation of parameter ranges.
- Actual gesture behavior using default settings.

## 6. Task 3 — Eye Tracking Accuracy

### Reported problem

The cursor does not land exactly where the user looks. Accuracy becomes worse when the user's head moves.

### Requirements

Inspect the entire gaze-processing pipeline:

- Face landmark detection.
- Eye landmark extraction.
- Gaze estimation.
- Head-pose estimation.
- Head movement compensation.
- Coordinate normalization.
- Calibration mapping.
- Screen resolution handling.
- Coordinate scaling.

Improve accuracy without replacing the existing MediaPipe implementation.

### Specific requirements

- Ensure normalized gaze coordinates map correctly to screen coordinates.
- Handle changes in head position.
- Reduce sensitivity to small natural head movements.
- Preserve the ability to reach screen edges and corners.
- Handle different screen resolutions safely.
- Avoid abrupt cursor jumps.

### Tests

- Center of screen.
- Four screen corners.
- Screen edges.
- Small head movements.
- Larger head movements.
- Different screen resolutions.
- Invalid landmark data.

## 7. Task 4 — Calibration Reliability

### Reported problems

- Pressing Space too early causes poor calibration.
- Bad calibration is accepted.
- Previous calibration is used automatically without asking.
- The user cannot clearly identify whether calibration is successful.

### Requirements

#### A. Gaze stability

- Require the user to look steadily at the calibration target.
- Measure gaze stability over a configurable interval.
- Do not accept a calibration point before stability is reached.
- Display clear visual feedback.

#### B. Calibration quality

- Calculate calibration quality using measurable error and stability metrics.
- Define a reasonable acceptance threshold.
- Reject poor calibration results.
- Explain why calibration failed.
- Allow retrying calibration.
- Never overwrite a valid calibration with an invalid result.

#### C. Previous calibration

- Detect whether a saved calibration exists.
- Ask whether to reuse it or perform a new calibration.
- Validate its compatibility with the current screen resolution and relevant configuration.
- Reject incompatible calibration data.
- Preserve valid saved calibration unless the user chooses to replace it.

#### D. Calibration usability

- Display clear instructions.
- Display the current calibration target.
- Show when a point has been accepted.
- Show calibration progress.
- Provide success and failure messages.

### Tests

- Early Space press.
- Stable gaze.
- Unstable gaze.
- Invalid calibration.
- Valid calibration.
- Recalibration.
- Existing calibration reuse.
- Incompatible saved calibration.
- Calibration persistence after restart.

## 8. Task 5 — Cursor Stability, Blinking and Smoothing

### Reported problems

- Cursor shakes when looking at a fixed location.
- Cursor jumps whenever the user blinks.
- Increasing smoothing makes the cursor too slow.

### Requirements

#### A. Cursor jitter

- Inspect noise in gaze measurements.
- Improve filtering.
- Consider a dead zone for insignificant movements.
- Consider adaptive smoothing.
- Preserve responsive movement.

#### B. Blink handling

- Detect temporary loss of valid eye measurements.
- Ignore invalid gaze samples during blinks.
- Keep the last valid cursor position.
- Resume movement after valid measurements return.
- Prevent invalid samples from producing large cursor jumps.

#### C. Filtering performance

- Do not solve all jitter problems by simply increasing smoothing.
- Balance stability and responsiveness.
- Avoid excessive latency.
- Keep filter parameters configurable where appropriate.

### Tests

- Fixed gaze position.
- Natural eye movement.
- Short blink.
- Longer blink.
- Temporary landmark loss.
- Rapid gaze movement.
- Recovery after invalid samples.
- Cursor response latency.

## 9. Task 6 — Screen Boundary Stability

### Reported problem

Looking at the top-left corner can stop or freeze the Desktop application.

### Requirements

- Inspect all coordinate boundary calculations.
- Handle negative coordinates.
- Handle coordinates outside the screen.
- Handle zero coordinates correctly.
- Prevent division-by-zero errors.
- Prevent invalid array indexing.
- Prevent exceptions caused by extreme coordinates.
- Ensure the application continues operating at all screen edges.

Do not simply restrict the user from reaching the top-left corner.

### Tests

- Top-left corner.
- Top-right corner.
- Bottom-left corner.
- Bottom-right corner.
- Coordinates outside screen bounds.
- Rapid movement between corners.
- Repeated boundary contact.

## 10. Task 7 — Scrolling

### Reported problem

Scrolling does not work at the default application strength.

### Requirements

- Inspect scroll gesture recognition.
- Inspect movement thresholds.
- Inspect scroll sensitivity.
- Inspect precise scrolling.
- Inspect fast scrolling.
- Ensure default settings produce functional scrolling.
- Prevent accidental scrolling during normal cursor movement.
- Preserve existing gesture behavior.
- Avoid introducing excessive sensitivity.

### Tests

- Default scroll strength.
- Precise scrolling.
- Fast scrolling.
- Upward scrolling.
- Downward scrolling.
- Gesture release.
- Accidental movement.
- Different sensitivity values.

## 11. Task 8 — Camera Permission and Lifecycle

### Reported problem

The camera turns on without asking the user.

### Requirements

- Display a clear explanation before activating the camera.
- Request explicit user consent.
- Start camera capture only after consent.
- Provide a way to stop camera capture.
- Release camera resources when the application closes.
- Handle unavailable cameras.
- Handle camera initialization failures.
- Avoid background camera activity after application exit.

Preserve the existing MediaPipe camera pipeline.

### Tests

- First launch.
- Consent granted.
- Consent denied.
- Camera unavailable.
- Camera initialization failure.
- Stop camera.
- Application exit.
- Restart.

## 12. Task 9 — Web Authentication Persistence

### Reported problem

Refreshing the website logs the user out.

### Requirements

Inspect:

- Token storage.
- Authentication initialization.
- Protected routes.
- Token validation.
- Token expiration.
- User state restoration.

Implement reliable session restoration.

Requirements:

- Preserve authenticated sessions after refresh when the token remains valid.
- Restore the user state correctly.
- Handle expired tokens.
- Handle invalid tokens.
- Do not weaken authentication security.
- Avoid exposing sensitive authentication information.

### Tests

- Refresh on Dashboard.
- Refresh on Devices.
- Refresh on Settings.
- Expired token.
- Invalid token.
- Logout.
- Browser restart, according to the intended session policy.

## 13. Task 10 — Website Explanation and Usability

### Reported problem

Users do not understand what the website does or why the Desktop application is required.

### Requirements

Add a clear explanation to the landing page, login page, or another appropriate location.

Explain:

- What Intentra is.
- How eye gaze and hand gestures control the computer.
- Why the Desktop application is required.
- How the website and Desktop application communicate.
- How to download and start the Desktop application.
- How to connect a computer using the existing pairing code.

Keep the existing design language and responsive layout.

Avoid unnecessary visual redesign.

## 14. Task 11 — Desktop Distribution and Installer

### Reported problems

- The installer does not contain the latest version.
- The Desktop application was not included in the submission.

### Requirements

Inspect:

- PyInstaller spec file.
- GitHub Actions release workflow.
- Desktop dependencies.
- MediaPipe models.
- Required assets.
- Runtime configuration.

Ensure:

- The latest committed Desktop source is packaged.
- All required modules and assets are included.
- MediaPipe models are included.
- The application runs without requiring Python to be installed.
- The application connects to the existing Cloud Run backend.
- Existing device pairing continues working.
- Application version is identifiable.
- The release workflow creates a valid Windows distribution.
- The GitHub Release contains the actual EXE or installer.
- The assignment package contains the Desktop distribution.

Do not include secrets, certificates, .env files, or private keys.

Test the executable on a clean Windows environment when possible.

If an installer is required, use an appropriate installer-generation mechanism rather than assuming a standalone EXE is an installer.

## 15. Task 12 — Docker Compose and Independent Deployment

### Reported problem

The submitted Compose file builds images from local folders, so the project cannot run independently on another computer.

### Requirements

Keep development and assignment Compose files separate.

The assignment Compose file must:

- Use prebuilt GHCR images.
- Not contain build directives.
- Not contain local source-code bind mounts.
- Use the existing MongoDB image/version.
- Use a named persistent MongoDB volume.
- Read required configuration from .env.
- Preserve service dependencies.
- Include suitable health checks.
- Work without local Web or Server source folders.

### Standalone verification

1. Create a temporary directory.
2. Copy only the assignment Compose file and required .env file.
3. Run Docker Compose configuration validation.
4. Pull the images.
5. Start all services.
6. Verify MongoDB health.
7. Verify backend startup.
8. Verify the backend health endpoint.
9. Verify the website.
10. Verify the updated Devices page.

Do not delete persistent MongoDB volumes.

After changes:

- Build updated Web and Server images.
- Tag them correctly.
- Push them to GHCR.
- Pull the updated images.
- Recreate the containers.
- Verify that the containers use the new images.

Do not claim that Cloud Run is updated unless a new revision has actually been deployed and verified.

## 16. Task 13 — PROJECT_INFO and Submission Documentation

### Reported problem

PROJECT_INFO was submitted in an incorrect format and without names.

### Requirements

- Inspect the existing PROJECT_INFO.
- Inspect the original assignment instructions if available.
- Determine the required format.
- Add actual project member names only when known.
- Never invent names.
- Include all required project information.
- Describe the actual implementation accurately.

Prepare a submission package containing:

- PROJECT_INFO in the required format.
- Desktop EXE or installer.
- Assignment Docker Compose file.
- Required documentation.
- Installation instructions.
- Execution instructions.
- Any other required submission files.

## 17. Task 14 — Final Regression Testing

After all previous tasks are completed:

- Run all frontend tests.
- Run the frontend production build.
- Run backend tests.
- Run Desktop tests.
- Run gesture tests.
- Run eye-tracking and calibration tests.
- Verify authentication persistence.
- Verify camera permission.
- Verify scrolling.
- Verify Desktop packaging.
- Verify Docker standalone execution.
- Verify the updated Devices page.
- Verify the Desktop pairing flow.

Distinguish pre-existing test failures from newly introduced failures.

Do not hide failing tests.

## 18. Task 15 — Final Release and Deployment Verification

Verify each deployment stage independently:

1. Local source code.
2. Local production build.
3. Docker images.
4. GHCR registry images.
5. Assignment Compose execution.
6. GitHub Desktop Release.
7. Cloud Run Web deployment.
8. Cloud Run Backend deployment, if changed.

For each stage, provide evidence.

Do not assume that pushing an image to GHCR automatically updates Cloud Run.

Do not assume that publishing a GitHub Release automatically updates the deployed website.

## 19. Final Completion Report

Prepare a final report with a table containing:

- Task number.
- Lecturer's reported issue.
- Root cause.
- Files modified.
- Changes implemented.
- Tests performed.
- Test results.
- Completion status.
- Remaining work.

Also provide:

- Updated application version.
- Desktop distribution location.
- GitHub Release URL, if published.
- GHCR image tags and digests.
- Docker Compose verification results.
- Cloud Run revision information, if deployed.
- All remaining manual steps.

A task can only be marked COMPLETE when its implementation has been tested successfully.

If a task cannot be completed, mark it BLOCKED and explain exactly why.

Do not mark untested functionality as complete.

## 20. Execution Policy

Execute this plan sequentially.

Do not skip tasks.

Do not start a new task until the current task has been implemented, tested, and documented.

If a task depends on missing information, unavailable credentials, external access, or hardware that cannot be tested, stop that task, document the blocker, and request the minimum information necessary.

Never fabricate test results or deployment success.