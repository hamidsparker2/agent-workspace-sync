Agent Workspace Sync
====================

Agent Workspace Sync keeps AI-assisted coding projects synchronized across multiple laptops. It works with Codex, Claude Code, Cursor, and other coding agents by uploading a project folder to a private GitHub repository and downloading it on another device.

Windows: install Python 3.11+, Git, GitHub CLI, and Gitleaks. Run install-windows.ps1 with PowerShell, or install CustomTkinter and open Open.pyw.

macOS: open Install-Mac.command after extracting this folder. It installs Git, GitHub CLI, Gitleaks, Tk, and CustomTkinter, opens the secure GitHub sign-in flow, builds Agent Workspace Sync.app in /Applications, and starts the app. If macOS blocks the command file, right-click it, choose Open, then choose Open again.

Choose New snapshot to create a private repository or select an existing private repository and choose Upload ZIP. Each upload creates a versioned project.zip Release asset. Choose the project folder once; Upload ZIP and Download reuse that folder. Download preserves local-only files and stops on conflicting edits. Previous snapshots remain available in the repository's Releases section.

The source folder is filtered before upload. Git metadata, credential files, common caches, dependency folders, links, and secret-like filenames are skipped. The staged contents are scanned with Gitleaks before anything is uploaded. GitHub has a 2 GiB limit for each Release asset.

On macOS, the system may ask Agent Workspace Sync to access the selected folder. Allow access to continue. If macOS reports Operation not permitted, open System Settings > Privacy & Security > Files and Folders and enable access for Agent Workspace Sync. If the folder is on a synced Drive location, Full Disk Access may be required.
