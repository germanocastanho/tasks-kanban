# TODO.md

## Core

- [ ] Close the production configuration baseline.
  - Split development, testing, and production configuration.
  - Require a valid `SECRET_KEY` in production.
  - Disable debug mode, detailed tracebacks, and the reloader in production.
  - Fail startup explicitly when required environment values are missing.
- [ ] Standardize validation and HTTP contracts.
  - Return `422` for invalid form or JSON fields.
  - Return `404` for missing resources and `409` for stale state conflicts.
  - Stop silently converting invalid `due_at` values into `None`.
  - Apply the same title, description, priority, assignee, and due-date limits to create
    and update operations.
  - Roll back SQLAlchemy sessions and log real database failures.
- [ ] Remove duplicate and nondeterministic board initialization.
  - Define one source for the default board and columns.
  - Separate automatic startup initialization from the explicit `seed` command.
  - Make startup and seed operations idempotent.
- [ ] Define SQLite data integrity and recovery.
  - Store runtime data outside the installation directory.
  - Document the database, WAL, temporary files, permissions, and concurrency limits.
  - Create a consistent backup before migrations.
  - Document manual restore and migration recovery.
  - Distinguish process health from database readiness.
- [ ] Complete and validate Alembic migrations.
  - Remove generated TODO comments from migration files.
  - Review upgrade and downgrade paths in the migration history.
  - Test an upgrade from an empty database and from the previous release.
  - Verify that supported downgrades preserve references and data.

## Validation

- [ ] Create the minimum CI quality gate.
  - Run pytest, Ruff lint, and Ruff formatting checks.
  - Apply migrations to an empty database.
  - Run migration smoke tests against a known database fixture.
  - Block merges and releases with failing tests or lint.
- [ ] Expand failure and concurrency tests.
  - Cover database outages and write failures.
  - Cover stale JSON moves, rollbacks, and CSRF failures.
  - Cover 404, 422, 409, and controlled 500 responses.
  - Ensure concurrent movements cannot leave invalid card positions.
  - Test upgrade, restore, restart, and seed behavior.
- [ ] Define a minimum test coverage target.
  - Identify critical paths for the coverage gate.
  - Report coverage in CI.
  - Review uncovered production failures before release.

## Desktop

- [ ] Choose the desktop runtime model.
  - Keep the existing Flask/Jinja/SQLite implementation.
  - Wrap the web interface in a dedicated desktop application.
  - Start a local server on an available port without development debug behavior.
  - Attach the server lifecycle to the desktop window.
  - Prevent or handle multiple application instances.
- [ ] Define desktop startup and shutdown behavior.
  - Open one window for the existing board.
  - Isolate executable, configuration, logs, and runtime data.
  - Stop local processes cleanly when the window closes.
  - Preserve data across restart and second-instance attempts.
- [ ] Create a reproducible PyInstaller build.
  - Add a versioned spec file.
  - Bundle templates, static assets, migrations, and application metadata.
  - Configure OS-specific icons and executable metadata.
  - Place runtime data outside the installation directory.
  - Generate checksums for release artifacts.
- [ ] Define supported desktop platforms.
  - Declare the supported Windows, macOS, and Linux targets.
  - Build each supported target in CI or in a documented build environment.
  - Smoke-test executables on clean machines.
- [ ] Implement release update and rollback policy.
  - Define semantic application versioning.
  - Preserve database and preferences during upgrades.
  - Back up the database before migrations.
  - Document manual or assisted updates.
  - Provide a clear incompatibility error and rollback instructions.

## Interface

- [ ] Add complete Portuguese localization.
  - Translate templates, validation messages, flash messages, and status text.
  - Externalize JavaScript labels and notifications.
  - Keep English as the fallback language.
  - Persist the selected language across restarts.
- [ ] Consolidate theme and calendar preferences.
  - Use one persistent preference model.
  - Respect the system theme only for the initial fallback.
  - Apply theme variables to calendar controls, badges, borders, and due dates.
  - Prevent an incorrect-theme flash during startup.
- [ ] Improve theme and control accessibility.
  - Add accurate labels and `aria-pressed` states.
  - Preserve visible keyboard focus.
  - Verify light and dark theme contrast.
  - Ensure controls work through keyboard and screen-reader paths.
- [ ] Validate complete keyboard accessibility.
  - Review navigation, focus order, landmarks, live regions, and error states.
  - Keep every drag-and-drop operation available through existing keyboard controls.
  - Validate confirmations and archive/restore flows.
  - Remove critical violations reported by automated accessibility tools.
- [ ] Define and implement PDF export.
  - Choose browser print/PDF or server-side generation.
  - Specify orientation, pagination, headers, visible scope, and filename.
  - Define whether archived cards and active filters are included.
  - Exclude editing controls and non-exported actions.
  - Test empty, normal, and large boards.

## Docs

- [ ] Expand project documentation.
  - Document development and desktop quick starts.
  - Document environment variables and secret handling.
  - Document migrations, seed, backup, and restore.
  - Document PyInstaller builds by platform.
  - Document architecture, SQLite limits, and troubleshooting.
- [ ] Add an operations guide.
  - Explain installation, startup, upgrade, backup, restore, and uninstall behavior.
  - Follow every procedure on a clean environment.
  - Keep README commands aligned with the Makefile and application scripts.
- [ ] Document desktop diagnostics.
  - Define log locations and formats.
  - Prevent card content and secrets from entering logs.
  - Include application version and operating system in diagnostics.
  - Document the minimum information for bug reports.
- [ ] Prepare a public API and architecture reference.
  - Document routes, configuration classes, models, and CLI commands.
  - Record database relationships and migration invariants.
  - List external assets and runtime dependencies.

## Tooling

- [ ] Add CI workflows for desktop support.
  - Run tests and lint on the same Python and OS versions used by supported releases.
  - Build desktop artifacts on release branches or tags.
  - Upload checksums and build logs for each artifact.
- [ ] Pin and audit runtime dependencies.
  - Reproduce installs from `requirements.txt`.
  - Add a dependency audit for known vulnerabilities.
  - Review heavy dependencies before adding them.
- [ ] Add release build scripts.
  - Define one command for test, build, checksum, and artifact inspection.
  - Keep build configuration under version control.
  - Avoid embedding source `.env`, test database, or cache files.
- [ ] Configure consistent lint and format settings.
  - Keep an 88-character line length.
  - Run Ruff checks and formatting in local Make targets and CI.
  - Add new rules deliberately instead of with broad suppressions.

## Release

- [ ] Declare the supported Python and runtime range.
  - Test the application against every supported Python version.
  - Keep desktop and web runtimes compatible with the same release.
- [ ] Complete a release candidate.
  - Run smoke tests on a clean desktop installation.
  - Validate upgrade and restore using representative test data.
  - Validate first start, restart, and duplicate-instance behavior.
  - Confirm that no development-only files are packaged.
- [ ] Publish and verify a desktop release.
  - Publish versioned executables and checksums.
  - Add concise release notes and upgrade instructions.
  - Verify the published artifact starts and opens the board.
- [ ] Maintain the changelog.
  - Record user-facing changes in `CHANGELOG.md`.
  - Mark migration requirements and breaking changes explicitly.
  - Close each release section only after verification is complete.
