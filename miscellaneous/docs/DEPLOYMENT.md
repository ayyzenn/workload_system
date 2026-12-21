# Deployment

The server runs only published images. It needs Docker with Compose v2, a
folder with a compose file, a `.env`, and nothing from this repository's source.

```text
server folder/
  docker-compose.yml   <- contents of docker-compose.server.yml from this repo
  .env                 <- real secrets, see CONFIGURATION.md
  storage/backup/      <- created on first start: settings/ and preferences/ backups
```

## Release an update

On the development machine:

```bash
./miscellaneous/scripts/publish.sh         # build + push ayyzenn/fwms-*:latest
```

On the server, if `docker-compose.server.yml` changed, paste its contents into
the server's `docker-compose.yml` first. Then:

```bash
docker compose pull
docker compose up -d
```

The backend applies schema patches when it starts. Check with
`docker compose ps` that `db` and `backend` are `healthy`, then open the site.

## First install

1. Install Docker and create the server folder.
2. Copy `docker-compose.server.yml` into it as `docker-compose.yml`.
3. Copy `miscellaneous/.env.example` into it as `.env` and set
   `POSTGRES_PASSWORD` and `FWMS_ADMIN_TOKEN` to long random values, and
   `FWMS_LOGIN_PASSWORD` to the sign-in password (see
   [CONFIGURATION.md](./CONFIGURATION.md)). The backend refuses to start with
   weak ones.
4. `docker compose pull && docker compose up -d`
5. Open `http://<server-IP>:8086` and sign in with `FWMS_LOGIN_USERNAME` /
   `FWMS_LOGIN_PASSWORD`. The database starts empty: use
   **Settings → Import all** with a backup file to load data.

## Backups

**Settings → Export all** and the Preferences JSON exports do two things:

- save a copy on the server in `storage/backup/settings/` or
  `storage/backup/preferences/`;
- download the same file to the browser that clicked Export.

Excel exports only download to the browser.

To restore, use **Settings → Import all** (or Preferences → Import) with one of
those files. Copy `storage/backup/` off the server now and then: the copies on
the server are lost if the disk fails.

The database itself lives in the Docker volume `fwms_postgres_data`. For a full
database dump:

```bash
docker compose exec db sh -c 'pg_dump -U "$POSTGRES_USER" "$POSTGRES_DB"' > fwms-$(date +%F).sql
```

## Moving from the old `docker compose up --build` setup

The old stack stored its database in a volume named after the folder (for
example `work_load_postgres_data`), and the new stack uses
`fwms_postgres_data`, so it starts with an empty database. To carry the data
over:

1. On the old stack: **Settings → Export all** and keep the downloaded file.
2. Stop the old stack (`docker compose down`, without `-v`, so the old volume
   is kept until you are sure).
3. Start the new stack and use **Settings → Import all** with that file.

## Restrict access

Set `FWMS_PUBLISH_HOST` in `.env` to the server's LAN IP so port 8086 is open
only on that interface, not on every network card (Wi-Fi included).
