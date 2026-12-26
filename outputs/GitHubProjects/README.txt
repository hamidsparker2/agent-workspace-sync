GitHub Projects
===============

Windows: install Python 3.11+ with Tk and run python -m pip install customtkinter. Install Git, GitHub CLI and Gitleaks and open Open.pyw.
macOS: open Install-Mac.command after extracting this folder. It installs Git, GitHub CLI, Gitleaks, Tk and CustomTkinter, opens the secure GitHub sign-in flow, configures Git credentials, and starts the app. A GitHub Projects.app shortcut is also available in /Applications. If macOS blocks the command file, right-click it, choose Open, then choose Open again. Later, use GitHub Projects from Applications.

Choose New snapshot to create a private repository or select your existing private repository and choose Upload ZIP. Each upload creates a versioned project.zip release asset. Choose the default project folder once. Upload ZIP and Download reuse this exact folder. Change folder updates the local mapping without moving files. Last push and Last pull show successful transfers on this device in local time. Older transfers have no recorded timestamp. Download keeps local-only files and stops on conflicting edits. Previous ZIP files are available in the repository's Releases section. Repositories without a snapshot are cloned.

The main window opens at a size that fits the primary actions. Its page scrolls vertically on shorter windows, while the repository list has its own scroll area. The layout also rearranges the snapshot controls when the window is narrow.

If the same file changed locally and in the downloaded snapshot, enable "Replace conflicting local files during Download" before Download. The downloaded version replaces the conflicting file or folder. Files that exist only locally remain.

On first use, macOS may ask GitHub Projects to access the folder you choose. Allow access to continue. If macOS reports "Operation not permitted", open System Settings > Privacy & Security > Files and Folders and enable access for GitHub Projects, then quit and reopen it. If access was previously denied or the folder is on a synced Drive location, add GitHub Projects under Full Disk Access. macOS does not allow installers to silently grant these privacy permissions; the user must approve the prompt or the setting.

The source .gitignore has no effect on a snapshot. Git metadata, credential files, common caches/dependencies and links are skipped. The staged contents are scanned for secrets before upload. GitHub has a 2 GiB per-asset limit.


Chat history links
------------------
Each upload opens a Project chat history dialog. Enter a name and paste a shared ChatGPT link, then use + to add it. New links appear first. Existing links from the most recent snapshot are preserved. Chat links + lets you view, open, rename by re-adding, or remove links and save the result to the latest snapshot without uploading another ZIP. Download displays the saved links after a successful pull and lets you save removals.
Links are stored in the release notes alongside the ZIP, so another device can retrieve them. This stores the URLs. Access to their content depends on ChatGPT and the creator's account.
