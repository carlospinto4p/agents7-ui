#!/usr/bin/env bash
# Build the agents7-ui desktop app and add it to the Linux applications menu,
# for the current user only. Installs, under ~/.local/share/:
#   - agents7-ui/agents7-ui, the app itself. It is a copy, so deleting
#     frontend/src-tauri/target/ does not break the menu entry.
#   - icons/hicolor/<size>/apps/agents7-ui.*
#   - applications/agents7-ui.desktop
#
# The app runs the Python code of this checkout. A change there needs only a
# restart of the app; a change under frontend/, or moving the checkout,
# needs this script again.
# --no-build installs the last build as it is.
#
# The entry is named agents7-ui.desktop because the window reports
# `agents7-ui` as its app id, and the desktop finds a window's icon by it.
set -euo pipefail

repo="$(cd "$(dirname "$0")/.." && pwd)"
built="$repo/frontend/src-tauri/target/release/agents7-ui"
icons="$repo/frontend/src-tauri/icons"
data="${XDG_DATA_HOME:-$HOME/.local/share}"
app="$data/agents7-ui/agents7-ui"
entry="$data/applications/agents7-ui.desktop"

# `--inexact` keeps the agents installed into the backend's environment.
uv sync --project "$repo/backend" --inexact --quiet

if [[ "${1:-}" != "--no-build" ]]; then
  corepack pnpm -C "$repo/frontend" exec tauri build --no-bundle
fi
[[ -x "$built" ]] || { echo "No app at $built. Run without --no-build first." >&2; exit 1; }

# `install` replaces the file instead of writing into it, so this works
# while the app is open.
install -Dm755 "$built" "$app"

install_icon() { install -Dm644 "$icons/$1" "$data/icons/hicolor/$2/apps/agents7-ui.${1##*.}"; }
install_icon 32x32.png 32x32
install_icon 64x64.png 64x64
install_icon 128x128.png 128x128
install_icon 128x128@2x.png 256x256
install_icon icon.png 512x512
install_icon ../../public/favicon.svg scalable

mkdir -p "$(dirname "$entry")"
cat >"$entry" <<EOF
# Installed by $repo/scripts/install_desktop_app.sh
[Desktop Entry]
Type=Application
Name=agents7
GenericName=Agent Workbench
Comment=Run agents, chat with them and correct what they say
Exec="$app"
Icon=agents7-ui
Terminal=false
Categories=Development;
Keywords=agents;llm;chat;eval;feedback;
StartupNotify=true
StartupWMClass=agents7-ui
EOF

# Each desktop refreshes its menu with its own tool; a missing one is fine.
command -v update-desktop-database >/dev/null && update-desktop-database "$data/applications" || true
command -v gtk-update-icon-cache >/dev/null && gtk-update-icon-cache -q -t "$data/icons/hicolor" || true
command -v kbuildsycoca6 >/dev/null && kbuildsycoca6 >/dev/null 2>&1 || true

echo "Installed $app"
echo "Installed $entry"
