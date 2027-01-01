#!/bin/bash
# Saves the database every hour and keeps 30 days. Runs as the metrobloom user.
# ponytail: the copies are on the same server, and photos are not included. Send both elsewhere before real customers come.
set -euo pipefail
to=/srv/metrobloom/backups
file="$to/metrobloom-$(date -u +%Y-%m-%d-%H%M).dump"
pg_dump -Fc -f "$file.part" metrobloom
pg_restore --list "$file.part" >/dev/null
mv "$file.part" "$file"
psql -qv ON_ERROR_STOP=1 metrobloom -c "INSERT INTO settings (key, value) VALUES ('last_backup_at', to_jsonb(now())) ON CONFLICT (key) DO UPDATE SET value = excluded.value"
find "$to" -name 'metrobloom-*.dump' -mtime +30 -delete
