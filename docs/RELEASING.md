# Making a release

Releases are built by GitHub Actions (`.github/workflows/release.yml`) when a version tag is pushed.

## One-time setup

1. **Signing key.** Updates are signed with an Ed25519 key, so a tampered release can't push code to anyone.
   - The private key is a 64-character hex string. It was generated into `%USERPROFILE%\.void-command-keys\update-signing-key.txt`. Keep a copy somewhere safe, such as a password manager. If it's lost, installed copies can't take updates any more and everyone has to reinstall.
   - In the GitHub repository go to **Settings → Secrets and variables → Actions → New repository secret**. Name it `UPDATE_SIGNING_KEY` and paste the hex string as the value.
   - The public half is in `dudecmd/update/__init__.py` (`PUBLIC_KEY`). The release build refuses to run if the two don't match.
2. **Repository name.** `REPO` in `dudecmd/update/__init__.py` must be the GitHub `owner/name`, because the app checks for updates there.
3. **Public or private.** The app's update check calls the GitHub API without signing in, so it only works when the repository is **public**. With a private repository, testers can still download the installer if they're collaborators, but the in-app update check will find nothing.

## Each release

1. Set the version in `dudecmd/__init__.py`, for example `__version__ = "0.9.0"`.
2. Commit, then tag and push:

   ```powershell
   git tag v0.9.0
   git push origin main v0.9.0
   ```

3. The workflow then:
   - runs the tests
   - fetches the speech models
   - builds `VoidCommand.exe` and `VoidUpdater.exe`
   - stages the install folder
   - smoke-tests it
   - zips only the components that changed since the last release
   - signs `update.json`
   - builds the installer
   - publishes the release with `SHA256SUMS.txt`

Release assets:

| File | For |
|---|---|
| `VoidCommand-Setup-<version>.exe` | New installs |
| `update.json` | The signed manifest the app reads |
| `pkg-<hash>.zip` | Changed components only. Unchanged ones point at the earlier release that has them, so **don't delete old releases**. |
| `SHA256SUMS.txt` | Hashes of every file |

## Components

| Component | Contents |
|---|---|
| `app` | `VoidCommand.exe`, `VoidUpdater.exe`, `themes/`, `assets/` (except voices), notices |
| `runtime` | `_internal/` (Python, Qt and other libraries) |
| `voices` | `assets/voices/` |
| `model-tiny.en`, `model-base.en` | The Light and Standard speech models |

The installer ships Light and Standard. Accurate (`small.en`, ~480 MB) isn't shipped. A tier the user doesn't have is never downloaded by an update.

## Building locally

```powershell
.venv\Scripts\python tools\fetch_models.py
.venv\Scripts\python -m PyInstaller --noconfirm dudecmd.spec
.venv\Scripts\python -m PyInstaller --noconfirm updater.spec
.venv\Scripts\python tools\release.py stage
out\stage\VoidCommand.exe
```

The installer needs [Inno Setup 6](https://jrsoftware.org/isinfo.php): `iscc /DAppVersion=0.9.0 packaging\installer.iss`.
