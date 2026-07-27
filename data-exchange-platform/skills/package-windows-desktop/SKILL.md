---
name: package-windows-desktop
description: Build, test, package, and verify the GX data exchange intelligence platform as a Windows desktop application. Use after website, crawler, scheduler, database, or agent changes when producing a portable distribution, installer EXE, release hashes, or diagnosing desktop packaging failures.
---

# Package GX Windows Desktop

Build a local-first Windows release that runs the website, database, scheduler,
crawlers, Playwright adapters, and DeepSeek agent from one desktop application.

## Non-negotiable release rules

- Never package the project `.env`, API keys, browser profiles, runtime logs, or a user's writable database.
- Build the seed database with SQLite backup through `scripts/prepare_seed.py`; do not copy a live WAL database directly.
- Keep writable state under `%LOCALAPPDATA%\GXDataPlatform`.
- Keep the PyInstaller output in `onedir` mode. Playwright and the large seed database make `onefile` slow and fragile.
- Treat `dist\GXDataPlatform\GXDataPlatform.exe` as part of its directory. Do not distribute that file alone.
- Preserve user data on uninstall. The installer may remove program files but must not remove `%LOCALAPPDATA%\GXDataPlatform`.

## Build workflow

Run from the project root:

```powershell
powershell -ExecutionPolicy Bypass -File .\skills\package-windows-desktop\scripts\build.ps1
```

Use `-SkipDependencies` when `.build-venv` is already current:

```powershell
powershell -ExecutionPolicy Bypass -File .\skills\package-windows-desktop\scripts\build.ps1 -SkipDependencies
```

The build script:

1. Creates or reuses `.build-venv`.
2. Installs project requirements and PyInstaller.
3. Produces a consistent database/snapshot seed.
4. Builds `dist\GXDataPlatform\`.
5. Creates `dist\GXDataPlatform-portable.zip`.
6. Prints the launcher SHA-256.

## Build the installer

Install the commercially usable open-source NSIS compiler under
`.build-tools\NSIS`. Verify the downloaded package against its published
SHA-256 before running it, then execute:

```powershell
powershell -ExecutionPolicy Bypass -File .\skills\package-windows-desktop\scripts\compile_installer.ps1
```

The final installer uses the versioned name declared by
`packaging\GXDataPlatform.nsi`, such as
`dist\GXDataPlatform-Setup-1.0.3.exe`.

## Required verification

Use a fresh temporary data directory so tests cannot modify real user data:

```powershell
$env:GX_DATA_HOME="$PWD\tmp\desktop-release-smoke"
$env:GX_DESKTOP_PORT="8877"
$env:GX_DESKTOP_NO_BROWSER="1"
Start-Process .\dist\GXDataPlatform\GXDataPlatform.exe
```

Verify all of the following:

- `GET /health` is HTTP 200, `db=true`, and `scheduler_healthy=true`.
- `/intelligence`, `/agent`, and `/price-intelligence` are HTTP 200.
- `/api/scheduler/status` exposes the expected scheduled jobs.
- `/api/agent/ui-health` confirms all agent static files exist.
- `/api/intelligence/overview` returns nonzero seeded catalog metrics.
- `scripts/validate_frontend.py` completes with zero browser errors when
  `PLATFORM_BASE_URL` points at the packaged port.
- Run one smoke test without `GX_DESKTOP_NO_BROWSER`. After the real Edge app
  window opens, wait at least 15 seconds and confirm the launcher process and
  `/health` are still alive. Do not infer GUI lifecycle correctness from the
  headless smoke test.
- Confirm the system tray menu is created. Closing or process-handoff of the
  Edge window must not stop the local service; only the tray `Exit` action
  should request a clean shutdown.
- A browser-backed exchange source reaches Playwright. If the build environment
  blocks outbound traffic, distinguish `ERR_NETWORK_ACCESS_DENIED` from a
  missing driver or browser-launch failure.
- A second launcher invocation for the same data directory does not start a
  second database/scheduler instance.

Stop only the smoke-test process you started. Then delete its temporary data
directory if it is no longer needed.

## Release handoff

Report:

- Installer and portable archive paths.
- File sizes and SHA-256 hashes.
- Test count and endpoint/browser verification results.
- The writable data path and where the user enters the DeepSeek key.
- That the installer is unsigned unless a code-signing certificate was applied;
  Windows SmartScreen may therefore show an unknown-publisher warning.
