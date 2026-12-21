# Configuration

Both compose files read a `.env` next to them. The template is
`miscellaneous/.env.example`. Never commit a real `.env`.

Generate secrets with:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

## Secrets

| Key | Dev default | Server | Meaning |
| --- | --- | --- | --- |
| `POSTGRES_USER` | `fwms` | required | Database user. |
| `POSTGRES_PASSWORD` | `fwms` | required, strong | Database password. Common weak values are refused in production. |
| `POSTGRES_DB` | `fwms` | required | Database name. |
| `FWMS_LOGIN_USERNAME` | `admin` | optional | Username for the web UI sign-in page. |
| `FWMS_LOGIN_PASSWORD` | `admin@123` when unset | required | Password for the web UI sign-in page. The backend checks it, so it is not in the JavaScript sent to browsers. Must be set on the server, at least 8 characters, and not a trivial value like `password123` or `admin`, or the server refuses to start. `admin@123` is accepted. |
| `FWMS_ADMIN_TOKEN` | unset | required, strong | Bearer token for destructive actions: **Settings → Reset all** and **Courses → Delete all**. The UI asks for it each time and never stores it. Unset in development keeps those actions closed. Not the database password. |

`POSTGRES_*` take effect only when the database volume is first created.
Changing them later does not change an existing database's credentials.

Settings export and import do not need the admin token.

The sign-in page keeps people out of the UI. It does not lock the API itself:
anyone who can reach the server's port can still call `/api` directly. Use
`FWMS_PUBLISH_HOST` and your network to limit who can reach it.

## Network

| Key | Default | Meaning |
| --- | --- | --- |
| `FWMS_PORT` | `8086` | Host port for the web UI. |
| `FWMS_PUBLISH_HOST` | `0.0.0.0` | Server only. Address the port is bound to; set the server's LAN IP to keep it off other interfaces. |
| `FWMS_CORS_ORIGINS` | `http://localhost:8086,http://127.0.0.1:8086` | Server only. Extra browser origins allowed to call the API directly. The UI is same-origin through nginx and does not need this. |

## Server only

| Key | Default | Meaning |
| --- | --- | --- |
| `FWMS_PULL_POLICY` | `always` | Compose `pull_policy` for the FWMS images. `missing` skips the check for newer images on every `up`. |
| `FWMS_POSTGRES_VOLUME` | `fwms_postgres_data` | Docker volume that holds the database. |

## Dev only

| Key | Default | Meaning |
| --- | --- | --- |
| `FWMS_APP_ENV` | `development` | `production` makes the dev backend refuse weak secrets, like the server does. |

## Set by the compose files

These are fixed in the compose files and normally need no change.

| Variable | Value | Meaning |
| --- | --- | --- |
| `APP_ENV` | `production` on the server | Turns on the secret checks. |
| `DATABASE_URL` | built from `POSTGRES_*` | SQLAlchemy connection string. |
| `MAX_UPLOAD_BYTES` | `15728640` (15 MB) | Largest import file. nginx allows up to 50 MB in front of it. |
| `FWMS_BACKUP_DIR` | `/var/lib/fwms/backup` | Where the backend writes backups inside the container. Mounted from `./miscellaneous/storage/backup` (dev) or `./storage/backup` (server). |
| `TZ` | `Asia/Karachi` | Time zone for timestamps and backup file names. |
