#!/bin/sh
set -eu
PUID="${PUID:-99}"; PGID="${PGID:-100}"
case "$PUID" in *[!0-9]*|'') echo "PUID must be numeric" >&2; exit 1;; esac
case "$PGID" in *[!0-9]*|'') echo "PGID must be numeric" >&2; exit 1;; esac
umask "${UMASK:-002}"
# Never chmod/chown a media library. Only create/chown this app's own data directories.
if [ "$(id -u)" = 0 ]; then
  mkdir -p /config/models /config/models-ggml /config/cache /config/work /config/transcripts /config/packages /config/logs /config/data /config/settings /config/inputs /config/exports
  chown "${PUID:-99}:${PGID:-100}" /config /config/models /config/models-ggml /config/cache /config/work /config/transcripts /config/packages /config/logs /config/data /config/settings /config/inputs /config/exports
  # If /dev/dri is passed through, keep its group so the unprivileged app user can open render nodes.
  EXTRA_GROUPS=""
  for dev in /dev/dri/renderD* /dev/dri/card*; do
    if [ -e "$dev" ]; then
      gid="$(stat -c %g "$dev" 2>/dev/null || true)"
      if [ -n "$gid" ] && [ "$gid" != "0" ] && [ "$gid" != "$PGID" ]; then
        case ",$EXTRA_GROUPS," in *",$gid,"*) ;; *) EXTRA_GROUPS="${EXTRA_GROUPS:+$EXTRA_GROUPS,}$gid" ;; esac
      fi
    fi
  done
  if [ -n "$EXTRA_GROUPS" ] && command -v setpriv >/dev/null 2>&1; then
    exec setpriv --reuid="$PUID" --regid="$PGID" --groups="${PGID},${EXTRA_GROUPS}" -- "$@"
  fi
  exec gosu "${PUID:-99}:${PGID:-100}" "$@"
fi
exec "$@"
