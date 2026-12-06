# Deploy on Coolify (Contabo VPS) with PostgreSQL

## 1. Push the repo
Coolify deploys from Git. Push this repo to GitHub/GitLab (private is fine) and connect it in Coolify.

## 2. Create the PostgreSQL database
Coolify → your Project → **+ New → Database → PostgreSQL**. Start it, then copy its
**Postgres URL (internal)**, e.g. `postgres://postgres:PASSWORD@<service-uuid>:5432/postgres`.

## 3. Create the app
**+ New → Application →** your Git repo, branch `main`.
- Build Pack: **Dockerfile**
- Port: **8000**
- Domain: e.g. `https://tools.thoufai.com` (point its DNS A record to the Contabo server IP first)
- Put the app and the database in the same Coolify project/network.

## 4. Environment variables (app → Environment Variables)
| Variable | Value |
|---|---|
| `DJANGO_SECRET_KEY` | long random string (`python -c "import secrets;print(secrets.token_urlsafe(50))"`) |
| `DJANGO_DEBUG` | `0` |
| `DJANGO_ALLOWED_HOSTS` | `tools.thoufai.com` |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | `https://tools.thoufai.com` |
| `DATABASE_URL` | the internal Postgres URL from step 2 |
| `DJANGO_SUPERUSER_USERNAME` / `DJANGO_SUPERUSER_PASSWORD` / `DJANGO_SUPERUSER_EMAIL` | optional: creates the admin user on first start (remove the password afterwards) |

## 5. Persistent storage for uploads (required)
Uploaded photos are saved as files, with their records in Postgres. (Videos are not uploaded: host them on YouTube and paste the link in "Screenshot or Video Link".) Without a volume they are lost on every redeploy.
App → **Persistent Storage → Add** → Volume mount, **Destination path `/app/media`**. Photos are small (max 10 MB each), so disk use stays low. Include this volume in your server backups.

## 6. Deploy
Click **Deploy**. On each start the container runs `migrate`, then gunicorn. Health check: `/healthz`.
Admin: `https://<domain>/admin/`.

## Notes
- Static files are served by WhiteNoise (collected at image build).
- Do not set `APP_PREFIX` in production (it is only for the code-server proxy).
- The form/list pages have no login. Before making the domain public, protect them
  (Django login or Coolify/Traefik basic auth).
- Backups: enable scheduled backups on the Postgres resource in Coolify.
- Local dev still uses SQLite when `DATABASE_URL` is unset.

## Login
All app pages require login (`/login/`); `/healthz` and static files stay public.
The login uses the Django users you create: `python manage.py createsuperuser`
(or the `DJANGO_SUPERUSER_*` variables). The admin at `/admin/` shares the same session.
To add another user, create one in the admin.

## Video compression tool (`/compress/`)
- The Docker image installs **ffmpeg** (apt). After a deploy, check in the app terminal: `ffmpeg -version`.
- Uploads (up to 2 GB) and results live on the `/app/media` volume under `compress/`; jobs and files are
  deleted after 24 h (`COMPRESS_JOB_TTL_HOURS`), cleaned on page visits or by `python manage.py cleanup_compression`.
- Disk: one job needs roughly input + output size (a few GB at peak). Size the volume/server accordingly.
- One video is encoded at a time (a lock on the media volume); others wait as "Queued". `preset slow` can take
  longer than the video itself on a small VPS.
- If the domain is proxied by Cloudflare (orange cloud), uploads are limited to 100 MB on the free plan.
  Use "DNS only" for the domain, or upload smaller files.
- If a container restarts mid-job, that job is marked failed ("Interrupted") and must be uploaded again.
