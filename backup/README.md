# Backup folder

Server-side exports land here (not browser downloads).

| Path | Contents |
|------|----------|
| `settings/` | Full system backups from **Settings → Export all** (`fwms-backup-*.json`), including `audit_logs` |
| `preferences/` | Preferences board JSON, draft JSON, and offerings Excel from the Preferences page |

Folders are created automatically on first export. JSON files under `preferences/` can be imported back via Preferences → Import.

Runtime backups (`fwms-backup-*.json`, preference JSON/Excel) are **gitignored**. Only this README and `.gitkeep` placeholders are versioned. Do not commit department dumps.

Settings → Export all writes a backup immediately (no administrator token).
Import all still asks you to confirm because it replaces current data.
Preference import/export is unchanged.
