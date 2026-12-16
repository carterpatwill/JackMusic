#!/usr/bin/env bash
# Turn on (or off) the Mac's hourly Spotify job (backend/spotify_sync.py).
#
#   scripts/spotify-sync-install.sh          # hourly, into the local data.db
#   scripts/spotify-sync-install.sh --live   # hourly, into the LIVE site's database
#   scripts/spotify-sync-install.sh --off    # turn it off
#
# Runs every hour while the Mac is awake (and right after it wakes or logs
# in); each run only fetches when the saved numbers are about a day old.
# Log: ~/Library/Logs/quigley-spotify-sync.log
set -euo pipefail

LABEL="com.quigleydiscovery.spotify-sync"
PLIST="$HOME/Library/LaunchAgents/$LABEL.plist"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
LOG="$HOME/Library/Logs/quigley-spotify-sync.log"

launchctl bootout "gui/$(id -u)/$LABEL" 2>/dev/null || true
if [[ "${1:-}" == "--off" ]]; then
  rm -f "$PLIST"
  echo "Spotify sync turned off."
  exit 0
fi

LIVE_ENV=""
WHERE="the local data.db"
if [[ "${1:-}" == "--live" ]]; then
  LIVE_ENV="<key>USE_LIVE_DB</key><string>1</string>"
  WHERE="the LIVE database"
fi

mkdir -p "$HOME/Library/LaunchAgents" "$(dirname "$LOG")"
cat > "$PLIST" <<EOF
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0">
<dict>
  <key>Label</key><string>$LABEL</string>
  <key>WorkingDirectory</key><string>$REPO</string>
  <key>ProgramArguments</key>
  <array>
    <string>$REPO/.venv/bin/python</string>
    <string>-m</string>
    <string>backend.spotify_sync</string>
  </array>
  <key>EnvironmentVariables</key>
  <dict>$LIVE_ENV</dict>
  <key>StartInterval</key><integer>3600</integer>
  <key>RunAtLoad</key><true/>
  <key>StandardOutPath</key><string>$LOG</string>
  <key>StandardErrorPath</key><string>$LOG</string>
</dict>
</plist>
EOF
launchctl bootstrap "gui/$(id -u)" "$PLIST"
echo "Spotify sync on: every hour into $WHERE. Log: $LOG"
