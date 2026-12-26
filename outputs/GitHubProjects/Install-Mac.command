#!/bin/bash
set -euo pipefail
cd "$(dirname "$0")"
export PATH="/opt/homebrew/bin:/usr/local/bin:$PATH"

if ! command -v brew >/dev/null 2>&1; then
  echo "Homebrew is required. Install it from https://brew.sh and run this file again."
  read -r -p "Press Enter to close..."
  exit 1
fi

brew install git gh gitleaks python-tk
mkdir -p "$HOME/.github-projects"
PYTHON="$(command -v python3)"
if [ -z "$PYTHON" ]; then
  echo "Python 3 is required."
  read -r -p "Press Enter to close..."
  exit 1
fi
"$PYTHON" -m venv "$HOME/.github-projects/venv"
"$HOME/.github-projects/venv/bin/python" -m pip install --upgrade pip customtkinter

# Keep the app payload in a stable location so the Launchpad app can start it.
mkdir -p "$HOME/.github-projects/app"
ditto "$PWD" "$HOME/.github-projects/app"
rm -rf "$HOME/.github-projects/app/__pycache__"

# Build a proper macOS app bundle with the supplied rounded-square icon.
APP="/Applications/Agent Workspace Sync.app"
BUILD_ROOT="$(mktemp -d "$HOME/.github-projects/build.XXXXXX")"
TMP_APP="$BUILD_ROOT/Agent Workspace Sync.app"
osacompile -o "$TMP_APP" "$PWD/GitHub Projects.applescript"
/usr/libexec/PlistBuddy -c 'Set :CFBundleIdentifier com.agentworkspacesync.desktop' "$TMP_APP/Contents/Info.plist" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c 'Add :CFBundleIdentifier string com.agentworkspacesync.desktop' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleName Agent Workspace Sync' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleDisplayName Agent Workspace Sync' "$TMP_APP/Contents/Info.plist" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c 'Add :CFBundleDisplayName string Agent Workspace Sync' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleIconFile GitHubProjects' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSDesktopFolderUsageDescription string Agent Workspace Sync needs access to the project folder you select so it can create a snapshot.' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSDocumentsFolderUsageDescription string Agent Workspace Sync needs access to the project folder you select so it can create a snapshot.' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSDownloadsFolderUsageDescription string Agent Workspace Sync needs access to the project folder you select so it can create a snapshot.' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSRemovableVolumesUsageDescription string Agent Workspace Sync needs access to the project folder you select so it can create a snapshot.' "$TMP_APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Add :NSNetworkVolumesUsageDescription string Agent Workspace Sync needs access to the project folder you select so it can create a snapshot.' "$TMP_APP/Contents/Info.plist"
ICONSET="$BUILD_ROOT/GitHubProjects.iconset"
mkdir -p "$ICONSET"
ICON="$HOME/.github-projects/app/assets/github-projects-icon.png"
for size in 16 32 128 256 512; do
  sips -z "$size" "$size" "$ICON" --out "$ICONSET/icon_${size}x${size}.png" >/dev/null
  double=$((size * 2))
  sips -z "$double" "$double" "$ICON" --out "$ICONSET/icon_${size}x${size}@2x.png" >/dev/null
done
iconutil -c icns "$ICONSET" -o "$TMP_APP/Contents/Resources/GitHubProjects.icns"
if [ -d "$APP" ]; then
  /System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -u "$APP" || true
  mv "$APP" "$HOME/.Trash/Agent Workspace Sync previous $(date +%s).app"
fi
ditto "$TMP_APP" "$APP"
/usr/libexec/PlistBuddy -c 'Set :CFBundleName Agent Workspace Sync' "$APP/Contents/Info.plist"
/usr/libexec/PlistBuddy -c 'Set :CFBundleDisplayName Agent Workspace Sync' "$APP/Contents/Info.plist" 2>/dev/null || \
  /usr/libexec/PlistBuddy -c 'Add :CFBundleDisplayName string Agent Workspace Sync' "$APP/Contents/Info.plist"
# Re-sign after changing Info.plist and resources so macOS can associate privacy
# prompts with this stable bundle identifier.
codesign --force --deep --sign - "$APP"
/System/Library/Frameworks/CoreServices.framework/Frameworks/LaunchServices.framework/Support/lsregister -f "$APP"

echo
if ! gh auth status --hostname github.com >/dev/null 2>&1; then
  echo "Sign in to GitHub in the next step."
  gh auth login --hostname github.com --web --git-protocol https
fi
gh auth setup-git --hostname github.com

chmod +x Open.command
echo
echo "Installation complete. Starting Agent Workspace Sync."
open -a "$APP"
