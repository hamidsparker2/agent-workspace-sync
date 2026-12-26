# Agent Workspace Sync

Keep AI-assisted coding projects in sync across multiple laptops.

Agent Workspace Sync is a desktop utility for people who use Codex, Claude Code, Cursor, or another coding agent on more than one computer. It lets you push a project folder to a private GitHub repository and pull it onto another laptop so you can continue working from the same project state.

## Why it exists

AI coding workflows often move between a primary laptop, a second laptop, and different workspaces. This tool provides one simple workflow:

```text
Laptop A → upload project snapshot → private GitHub repository
Laptop B ← download and merge snapshot ← private GitHub repository
```

The project files are stored as versioned ZIP assets in GitHub Releases. Each upload creates a new snapshot, so previous versions remain available.

## Features

- Sync project folders between multiple laptops
- Works alongside Codex and other coding agents
- Create a new private GitHub repository or use an existing one
- Upload and download versioned project snapshots
- Remember a local folder for each repository
- Verify upload and download checksums
- Scan staged files with Gitleaks before upload
- Exclude credentials, secrets, caches, virtual environments, and dependency folders
- Keep local-only files when downloading
- Detect local/remote conflicts before overwriting files
- Optionally replace conflicts with an explicit user action
- Store named shared ChatGPT conversation links in Release notes

## Download

Download the latest release from [GitHub Releases](https://github.com/hamidsparker2/agent-workspace-sync/releases).

- **Windows:** download `Agent-Workspace-Sync-Windows.zip`, extract it, and run `install-windows.ps1` with PowerShell.
- **macOS:** download `Agent-Workspace-Sync-macOS.zip`, extract it, and open `Install-Mac.command`.

The packages include the application source, launchers, installers, security scan configuration, and app icon.

## Requirements

### Windows

- Python 3.11 or newer with Tkinter
- Git
- GitHub CLI (`gh`)
- Gitleaks

The Windows installer installs the Python `customtkinter` dependency and creates a Start Menu shortcut. If you prefer to run the app manually:

```powershell
py -m pip install customtkinter
py Open.pyw
```

### macOS

The macOS installer uses Homebrew to install Git, GitHub CLI, Gitleaks, Python/Tk, and CustomTkinter. It then creates `Agent Workspace Sync.app` in `/Applications` and starts it.

If macOS blocks the command file, right-click it, choose **Open**, and confirm **Open** again.

## Typical workflow

1. Launch Agent Workspace Sync and use **Account access** to sign in to GitHub.
2. On the first laptop, choose **New snapshot**, enter a repository name, and select the project folder.
3. The app filters excluded files, scans the staged snapshot for secrets, compresses it, and uploads `project.zip` to a private GitHub Release.
4. On another laptop, sign in with the same GitHub account and select the repository.
5. Choose **Download** and select the local project folder.
6. Open the project in Codex or your preferred coding agent and continue working.
7. Upload again whenever you want to create a new cross-device snapshot.

Each upload receives a tag such as `project-zip-20261226-...`. Older snapshots remain in the repository's Releases page.

## Conflict behavior

Downloads are intentionally conservative. Files that exist only on the local laptop are preserved. If the same file changed locally and in the downloaded snapshot, the download stops and asks you to resolve the conflict.

After reviewing the files, enable **Replace local conflicts during Download** only when the remote version should win.

## Security and privacy

- Project repositories created by the app are private and must belong to your GitHub account.
- Git metadata, credential files, common caches, virtual environments, `node_modules`, and secret-like filenames are excluded from snapshots.
- Gitleaks scans the staged snapshot before any upload. If the scan finds a possible secret, nothing is uploaded.
- Release assets are stored in GitHub and follow GitHub repository permissions.
- ChatGPT links are stored as URLs in Release notes; the conversation contents are not copied.
- GitHub limits a single Release asset to 2 GiB.
- macOS may require Files and Folders or Full Disk Access permission for the selected project folder.

## Project layout

```text
outputs/GitHubProjects/
├── projects.py             # UI, snapshot, upload, download, and conflict logic
├── Open.pyw                # Windows launcher
├── Open.command            # macOS command-line launcher
├── Install-Mac.command     # macOS installer and app-bundle builder
├── install-windows.ps1     # Windows installer
├── GitHub Projects.applescript
└── assets/                 # Application icons
```

## License

This repository is published for personal and team use. Add a formal open-source license before redistributing it under specific terms.
