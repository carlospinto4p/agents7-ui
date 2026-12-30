#!/usr/bin/env bash
# Screenshot the REAL agents7-ui window (Tauri's WebKitGTK webview), fully
# off-screen: the app runs inside a headless cage compositor with its own
# Wayland socket and its own D-Bus session, and grim captures it. No window
# appears on the desktop, focus is never touched, and an app already
# open is not reached (single-instance looks for it on the session bus).
# AGENTS_FOLDER, when set, is the agents folder it shows. PAGE is the page it
# opens on, such as `reads`; only a debug build reads it.
#
# Needs: cage, grim, ImageMagick, dbus-run-session, and a debug build:
#   corepack pnpm -C frontend exec tauri build --debug --no-bundle
#
# Usage: scripts/headless_shot.sh <output.png>
# AGENTS7_UI_APP=<path> photographs another build, such as the installed one.
set -u

here="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
bin="${AGENTS7_UI_APP:-$here/frontend/src-tauri/target/debug/agents7-ui}"
out="$(realpath -m "${1:?output.png}")"

if [[ -z "${_AGENTS7_SHOT_INNER:-}" ]]; then
  for tool in cage grim magick dbus-run-session; do
    command -v "$tool" >/dev/null || { echo "error: $tool not found" >&2; exit 1; }
  done
  [[ -x "$bin" ]] || { echo "error: build first: corepack pnpm -C frontend exec tauri build --debug --no-bundle" >&2; exit 1; }
  # Its own runtime folder: a private session must not take over the
  # desktop's. A core limit of one byte: a crash leaves no crash record.
  runtime="$(mktemp -d)"
  # The document portal of the private session can still be unmounting
  # its folder in here when the session ends: retry for a few seconds.
  trap 'for _ in 1 2 3 4 5; do rm -rf "$runtime" 2>/dev/null && break; sleep 1; done' EXIT
  env XDG_RUNTIME_DIR="$runtime" _AGENTS7_SHOT_INNER=1 WLR_BACKENDS=headless WLR_LIBINPUT_NO_DEVICES=1 \
    prlimit --core=1:1 -- dbus-run-session -- cage -- "${BASH_SOURCE[0]}" "$out" 2>/dev/null
  exit $?
fi

# Inside cage. Throwaway folders keep the webview's storage and the agents
# folder out of the user's real ones.
data="$(mktemp -d)"
if [[ -n "${AGENTS_FOLDER:-}" ]]; then
  mkdir -p "$data/dev.agents7.ui"
  printf '{"agents_folder": "%s"}' "$AGENTS_FOLDER" >"$data/dev.agents7.ui/settings.json"
fi
env -u DISPLAY GDK_BACKEND=wayland XDG_DATA_HOME="$data" XDG_CONFIG_HOME="$data" \
  AGENTS7_UI_PAGE="${PAGE:-}" "$bin" >/dev/null 2>&1 &
app=$!
trap 'kill "$app" 2>/dev/null; wait "$app" 2>/dev/null; rm -rf "$data"' EXIT

# The webview paints after the window maps: retry until the frame has real
# content (a blank frame has one colour), then let the reads finish.
rc=1
for _ in $(seq 1 30); do
  sleep 1
  grim "$out" 2>/dev/null || continue
  if [[ "$(magick identify -format '%k' "$out" 2>/dev/null || echo 1)" -gt 100 ]]; then
    rc=0
    break
  fi
done
if [[ "$rc" -eq 0 ]]; then
  sleep 3
  grim "$out"
fi
exit "$rc"
