# TODO.md

## Bugs

- [x] Fix card fields that ignore the mouse in Chrome and Firefox.
  - Remove the Sortable `filter` in `board.js`, which blocks mouse focus on card fields.
  - Rely on `handle`, which already limits where a drag starts.
- [x] Fix due dates that expire at the wrong hour outside UTC.
  - Treat `due_at` as local wall-clock time, which is what stored rows already hold.
  - Test the overdue state in a timezone other than UTC.
- [x] Fix saves and drags that fail once a page is one hour old.
  - Tie CSRF tokens to the session instead of expiring them.
  - Test both actions from a page older than one hour.
- [x] Fix the Move control that sends a dragged card back to its old column.
  - Update the destination list after a drag; today it keeps the previous column.
- [x] Fix `flask run` enabling debug mode in production through `FLASK_DEBUG`.
  - Enforce what `CONFIGURATION.md` promises; `make run` is not affected.
- [x] Fix the blank space around description previews.
  - Drop `pre-wrap`, which adds 76 px to each card, and hide empty previews.
- [x] Fix the Internal Server Error on a database without tables.
  - Report a missing or outdated database instead of a change that failed to save.
  - Migrate the database before `make seed` adds the sample cards.

## Core

- [x] Close the production configuration baseline.
- [x] Remove duplicate and nondeterministic board initialization.
- [x] Define SQLite data integrity and recovery.
- [x] Complete and validate Alembic migrations.
- [x] Standardize validation and HTTP contracts.
  - Return `409` when an edit is based on an outdated card.
  - Return `404` instead of `500` for identifiers beyond the SQLite integer range.
- [x] Give columns an explicit completion state.
  - Let the user mark a column as done, regardless of its name or position.
  - Stop treating cards in that column as overdue.
  - Drop the unused `wip_limit` field and badge in the same migration.
- [x] Modernize Markdown rendering.
  - Replace the deprecated `bleach` package and keep bare URLs clickable.
  - Support fenced code blocks and lists that directly follow a paragraph.
  - Strip `id` and `class` attributes from card descriptions.
  - Show images as links, so the board never contacts another site by itself.
- [x] Harden the local HTTP surface.
  - Accept only local hosts through `TRUSTED_HOSTS` to block DNS rebinding.
  - Send a Content Security Policy and remove inline event handlers.

## Validation

- [ ] Create the minimum CI quality gate.
  - Block merges and releases with failing tests or lint.
- [ ] Expand failure and concurrency tests.
  - Ensure concurrent movements cannot leave invalid card positions.
  - Cover a locked database and the outdated state of `/ready`.
  - Restore a backup and restart on the same data.
- [x] Add browser smoke tests.
  - Cover drag-and-drop, keyboard moves, inline editing, and the theme toggle.
  - Fail on critical violations from an automated accessibility check.
- [ ] Define a minimum test coverage target.
  - Identify critical paths for the coverage gate.
  - Report coverage in CI.
  - Review uncovered production failures before release.

## Desktop

- [ ] Choose the desktop runtime model.
  - Keep the existing Flask/Jinja/SQLite implementation.
  - Wrap the web interface in a dedicated desktop application; evaluate `pywebview`.
  - Replace `app.run` with a production WSGI server on an available port.
  - Attach the server lifecycle to the desktop window.
- [ ] Define desktop startup and shutdown behavior.
  - Create and store `SECRET_KEY` on first run; production does not start without it.
  - Back up the database and apply pending migrations at startup.
  - Open one window for the existing board.
  - Handle restarts and a second instance without losing data.
  - Isolate executable, configuration, logs, and runtime data.
  - Stop local processes cleanly when the window closes.
- [ ] Create a reproducible PyInstaller build.
  - Add a versioned spec file.
  - Bundle templates, static assets, migrations, and application metadata.
  - Resolve template and static folders from `BASE_DIR` instead of `../`.
  - Configure a favicon, OS-specific icons, and executable metadata.
- [ ] Define supported desktop platforms.
  - Declare the supported Windows, macOS, and Linux targets.
  - Build each supported target in CI or in a documented build environment.
  - Smoke-test executables on clean machines.
- [ ] Implement release update and rollback policy.
  - Define semantic application versioning.
  - Preserve database and preferences during upgrades.
  - Document manual or assisted updates.
  - Provide a clear incompatibility error and rollback instructions.

## Interface

- [ ] Separate reading a card from editing it.
  - Show only the title, badges, and a description excerpt until a card is opened.
  - Edit in place through native `<details>`, with Save as the single primary action.
  - Give every field a visible label; today labels exist only for screen readers.
  - Never discard unsaved text silently when another card is saved or moved.
- [ ] Reduce each column to its cards and one primary action.
  - Create a card from its title alone and leave the other fields to editing.
  - Reveal the rename form on demand.
  - Show an empty state in columns without cards.
- [ ] Expose the existing filters in the interface.
  - Add search, assignee, priority, and overdue controls; today they need a typed URL.
  - Show active filters and one action to clear them.
  - Keep filters after creating, editing, moving, or archiving a card.
  - Make drag-and-drop work on a filtered board instead of failing with `409`.
- [ ] Make errors and feedback recoverable.
  - Keep typed values after a rejected new card or column name, beside its error.
  - Warn about a newer card also when a page reload brings typed text back.
  - Replace the archive confirmation with an undo action.
  - Return focus and scroll position after creating, archiving, or restoring a card.
  - Style and translate error pages, and link them back to the board.
- [ ] Make due dates readable at a glance.
  - Show the time and an unambiguous date format.
  - Reserve the alert color for overdue cards and name that state in text.
  - Remove the endless pulse animation.
- [ ] Improve theme and control accessibility.
  - Raise text contrast to 4.5:1; 9 of 11 light and 3 of 11 dark color pairs fail.
  - Give the card lists a role; a plain `div` cannot carry their label.
  - Then fail the browser tests on `serious` violations too, not only `critical`.
- [ ] Validate complete keyboard accessibility.
  - Review navigation, focus order, landmarks, live regions, and error states.
  - Keep every drag-and-drop operation available through existing keyboard controls.
  - Disable up and down controls at the edges of a column.
  - Validate archive, undo, and restore flows.
- [x] Save the theme with the runtime data.
  - Store it in the database; `localStorage` is lost when the port changes.
  - Render it on the server, so a slow load cannot flash the wrong one.
  - Soften the toggle corners, keep one label, and let `aria-pressed` carry the state.
- [x] Add a language button beside the theme toggle.
  - Save the language with the runtime data, like the theme.
- [x] Add complete Portuguese localization.
  - Translate templates, validation messages, flash messages, and status text.
  - Externalize JavaScript labels and notifications.
  - Keep English as the fallback language.
- [ ] Define and implement PDF export.
  - Choose browser print/PDF or server-side generation.
  - Specify orientation, pagination, headers, visible scope, and filename.
  - Define whether archived cards and active filters are included.
  - Exclude editing controls and non-exported actions.
  - Test empty, normal, and large boards.
- [ ] Remove the 28 unused rules in `app.css`.

## Docs

- [ ] Expand project documentation.
  - Link the guides from the README and fix the `DATA_DIR` pointer in `OPERATIONS.md`.
  - State that `DATA_DIR` must be absolute; relative paths resolve inside `instance/`.
  - Document PyInstaller builds by platform.
  - Document troubleshooting.
- [ ] Complete the operations guide for desktop use.
  - Explain installation, startup, upgrade, and uninstall behavior.
  - Follow every procedure on a clean environment.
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
  - Separate development tools from runtime requirements.
  - Add a dependency audit for known vulnerabilities.
  - Review heavy dependencies before adding them.
- [ ] Add release build scripts.
  - Define one command for test, build, checksum, and artifact inspection.
  - Keep build configuration under version control.
- [ ] Configure consistent lint and format settings.
  - Enforce the 88-character limit with `E501`; 39 docstrings in `src/` exceed it.
  - Add new rules deliberately instead of with broad suppressions.

## Release

- [ ] Declare the supported Python and runtime range.
  - Test the application against every supported Python version.
  - Keep desktop and web runtimes compatible with the same release.
- [ ] Complete a release candidate.
  - Run smoke tests on a clean desktop installation.
  - Validate upgrade and restore using representative test data.
  - Validate first start, restart, and duplicate-instance behavior.
  - Confirm that no `.env`, test database, cache, or development-only file is packaged.
- [ ] Publish and verify a desktop release.
  - Publish versioned executables and checksums.
  - Add concise release notes and upgrade instructions.
  - Verify the published artifact starts and opens the board.
- [ ] Maintain the changelog.
  - Record user-facing changes in `CHANGELOG.md`.
  - Mark migration requirements and breaking changes explicitly.
  - Close each release section only after verification is complete.
