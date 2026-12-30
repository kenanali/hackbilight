#!/usr/bin/env bash
# Test, back up, copy, verify. AppDaemon reloads the app by itself when the file changes.
#   tools/deploy.sh            deploy appdaemon/apps/hackbilight.py
#   tools/deploy.sh rollback   put the previous copy back
# Needs SSH access to the "Terminal & SSH" app: HA_SSH=root@homeassistant.local
set -euo pipefail
cd "$(dirname "$0")/.."
HOST="${HA_SSH:?Set HA_SSH, for example root@homeassistant.local}"
LIVE=/app_configs/a0d7b954_appdaemon/apps/hackbilight.py
KEEP=/app_configs/a0d7b954_appdaemon/hackbilight.previous   # outside apps/, so AppDaemon ignores it
if [ "${1:-}" = rollback ]; then
  ssh "$HOST" "cp $KEEP $LIVE && sha256sum $LIVE"; echo "Rolled back."; exit
fi
FILE=appdaemon/apps/hackbilight.py
python3 tests/test_hackbilight.py > /dev/null && echo "Tests pass."
if command -v sha256sum > /dev/null; then WANT=$(sha256sum "$FILE"); else WANT=$(shasum -a 256 "$FILE"); fi  # some Macs only have shasum
WANT=${WANT%% *}
ssh "$HOST" "cat > /tmp/hackbilight.new" < "$FILE"
GOT=$(ssh "$HOST" "sha256sum /tmp/hackbilight.new" | cut -d' ' -f1)
[ "$WANT" = "$GOT" ] || { echo "The copy arrived damaged; nothing was changed."; exit 1; }
ssh "$HOST" "cp $LIVE $KEEP && cp /tmp/hackbilight.new $LIVE && rm /tmp/hackbilight.new"
echo "Deployed. Now check the AppDaemon log for 'Ready. Strip zones:'."
