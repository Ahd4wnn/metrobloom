#!/bin/bash
# Proves that the newest backup can be used: restores it into an empty database and compares it. Run as root.
set -euo pipefail
db=metrobloom_restore_check
pg() { sudo -u postgres "$@"; }
trap 'pg dropdb --if-exists $db' EXIT
systemctl start metrobloom-backup.service
file=$(ls -1 /srv/metrobloom/backups/metrobloom-*.dump | tail -n 1)
pg createdb -O metrobloom $db
sudo -u metrobloom pg_restore --no-owner --exit-on-error -d $db "$file"
for t in users plants orders refunds settings; do
    a=$(pg psql -Atc "SELECT count(*) FROM $t" metrobloom); b=$(pg psql -Atc "SELECT count(*) FROM $t" $db)
    echo "$t: $a now, $b in the backup"; [ "$a" = "$b" ] || { echo "different: run again when nobody is ordering"; exit 1; }
done
echo "restore ok: $file"
