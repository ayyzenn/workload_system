#!/bin/sh
# Create the backup folders, then run the API as the owner of the mounted
# backup folder so the JSON files it writes stay editable on the host
# (a bind mount created by Docker would otherwise fill up with root-owned files).
set -eu

BACKUP_DIR="${FWMS_BACKUP_DIR:-/var/lib/fwms/backup}"
mkdir -p "$BACKUP_DIR/settings" "$BACKUP_DIR/preferences"

uid=$(stat -c '%u' "$BACKUP_DIR")
gid=$(stat -c '%g' "$BACKUP_DIR")
if [ "$(id -u)" = 0 ] && [ "$uid" != 0 ]; then
  chown "$uid:$gid" "$BACKUP_DIR/settings" "$BACKUP_DIR/preferences"
  exec python -c 'import os,sys; gid,uid=int(sys.argv[1]),int(sys.argv[2]); os.setgroups([gid]); os.setgid(gid); os.setuid(uid); os.execvp(sys.argv[3], sys.argv[3:])' "$gid" "$uid" "$@"
fi
exec "$@"
