# The server

Ubuntu 24.04, shared with other sites. MetroBloom has its own user (`metrobloom`), folder (`/srv/metrobloom`), database (`metrobloom`, reached without a password through the local socket), ports (8040 server, 3040 website, both only on the server itself) and Nginx file. Never upgrade, restart or change anything that the other sites use. Nginx: `nginx -t`, then only `systemctl reload nginx`.

| What | How, as root |
|---|---|
| Put the newest version from GitHub live | `bash /srv/metrobloom/app/deploy/deploy.sh` |
| See what is wrong | `journalctl -u metrobloom-api -u metrobloom-worker -u metrobloom-web -n 100` |
| Make the owner's account | `cd /srv/metrobloom/app/backend && sudo -u metrobloom .venv/bin/python -m app.cli create-owner --phone 98xxxxxxxx --name Name` |
| Prove that the newest backup works | `bash /srv/metrobloom/app/deploy/restore-check.sh` |

Settings and secrets: `/srv/metrobloom/app/backend/.env` and `firebase-key.json`, readable only by `metrobloom`. Backups: every hour in `/srv/metrobloom/backups`, kept 30 days.

## First time on a new server

1. Install `nginx`, `postgresql`, `certbot`, `python3-certbot-nginx`, Node 22 and `ffmpeg`. Make the user with home `/srv/metrobloom`, the folders `media/public`, `media/private` and `backups`, and the role and database `metrobloom`. Install `uv` for that user and clone this repository to `/srv/metrobloom/app`.
2. Write `backend/.env`: `ENV`, `DATABASE_URL=postgresql+psycopg://metrobloom@/metrobloom?host=/var/run/postgresql`, `SITE_ORIGIN`, `SECRET_KEY`, `MEDIA_DIR=/srv/metrobloom/media`, and `PUSH_KEY` from `python -m app.cli create-push-key`. Add `firebase-key.json`.
3. Run `deploy.sh`. Copy `nginx.conf` to `/etc/nginx/sites-available/metrobloom.in`, link it in `sites-enabled`, reload, then `certbot --nginx -d metrobloom.in -d www.metrobloom.in --redirect`.

## Before real customers come

The server now runs as a test (`ENV=staging`, `BETA_CODES=1`): login codes appear on the screen, so anyone who knows a phone number can open that account. The owner switched off the authenticator app for owners and admins (`AUTHENTICATOR=0`), so this is true for them too. Before launch, take both lines out of `.env`: that brings SMS codes and the authenticator back. The sample staff have other numbers here than in `demo.py`, because that file is public. To launch: empty the sample data, set `ENV=production`, take `BETA_CODES` out, add the SMS, WhatsApp and Razorpay keys, take the `noindex` line out of the Nginx file, and send the backups and photos to a second place.
