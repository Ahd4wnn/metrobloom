#!/bin/bash
# Puts the newest version from GitHub on the server. Run as root: bash /srv/metrobloom/app/deploy/deploy.sh
# ponytail: the website is built in place, so a page can fail to load for a few seconds. Build beside it when that matters.
set -euo pipefail
{  # read whole before it starts, because the first step can replace this file
app=/srv/metrobloom/app
me() { sudo -u metrobloom -H nice -n 10 bash -c "set -e; export PATH=/srv/metrobloom/.local/bin:\$PATH; cd $app; $1"; }
me "git pull --ff-only"
me "cd backend; uv sync --frozen --no-dev"
me "cd web; npm ci --no-audit --no-fund --loglevel=error; npm run build --silent >/dev/null"
if systemctl is-active -q metrobloom-api; then systemctl start metrobloom-backup.service; fi
me "cd backend; .venv/bin/alembic upgrade head"
cp $app/deploy/metrobloom-*.service $app/deploy/metrobloom-*.timer /etc/systemd/system/
systemctl daemon-reload
systemctl enable -q metrobloom-api metrobloom-worker metrobloom-web metrobloom-backup.timer
systemctl restart metrobloom-api metrobloom-worker metrobloom-web
systemctl start metrobloom-backup.timer
for _ in $(seq 1 30); do
    if curl -fsS -m 3 -o /dev/null http://127.0.0.1:8040/healthz 2>/dev/null && curl -fsS -m 5 -o /dev/null http://127.0.0.1:3040/ 2>/dev/null; then
        echo "MetroBloom is running: $(git -c safe.directory=$app -C $app log -1 --format='%h %s')"; exit 0
    fi
    sleep 1
done
echo "It did not start. See: journalctl -u metrobloom-api -u metrobloom-web -n 50"; exit 1
}
