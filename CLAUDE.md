# attaccateARR — handoff for Claude

Home NAS + full *arr media stack as **Docker Compose**, running on **easy-server**
(`~/Projects/easy-server`, read its CLAUDE.md for access/host details), designed to move later to a
Raspberry Pi / mini PC by changing only `.env` and `host/`.
User-facing docs (Italian): `README.md`, `docs/` (architettura, componenti, operazioni) — keep them
updated when things change. Same user rules as easy-server (Italian, short, Conventional Commits in
English, no secrets in output, ask before destructive actions).

## Files
| File | Role |
|------|------|
| `compose.yaml` | 12 services, all `network_mode: host`, `restart: unless-stopped` |
| `.env.example` → `.env` | PUID/PGID 1100, TZ, `DOCKER_GID=110`, CONFIG `/srv/arr/config`, DATA `/srv/arr/data`, `HOMEPAGE_ALLOWED_HOSTS`, `LOCAL_SUBNETS` |
| `secrets.env` (gitignored, 600) | `ADMIN_USER=admin`, `ADMIN_PASSWORD=<random>`; never print it |
| `host/setup.sh` | user/group `arr`, data dirs, Samba (groups `nas`, `nasadmin`, admin smb user), nftables `62_arr.nft`, Docker `daemon.json` (iptables off, no bridge) |
| `host/nftables-arr.nft` | wlan: web UIs + 445; any: 6881 tcp/udp |
| `samba/smb.conf` | shares `Media` (ro, `@nasadmin` rw) and `Condivisa` (`/srv/share/condivisa`); force user `arr` |
| `homepage/*.yaml` | Homepage config; keys via `{{HOMEPAGE_VAR_*}}` |
| `scripts/deploy.sh [setup\|provision]` | tar → host `/opt/attaccateARR`, `docker compose pull && up -d`; `setup` runs host/setup.sh; `provision` runs provision.py |
| `scripts/provision.py` | idempotent wiring through the apps' APIs (runs on the host as root) |

Deploy from the PC (in this folder):
```sh
E=/home/voodoo/Projects/easy-server/work/ssh
ARR_HOST=easy@192.168.1.17 ARR_SSH_OPTS="-i $E/id_ed25519 -o IdentitiesOnly=yes -o BatchMode=yes -o UserKnownHostsFile=$E/known_hosts" SUDO_PASS=easy-temp scripts/deploy.sh provision
```
On the host: `cd /opt/attaccateARR && sudo docker compose ps|logs <svc>|up -d`.

## Services
| Service | Port | Image | Notes |
|---------|------|-------|-------|
| Homepage | 3001 | ghcr.io/gethomepage/homepage | `PGID=${DOCKER_GID}` to read docker.sock (group_add is lost when it drops to PUID) |
| Jellyfin | 8096 | lscr.io/linuxserver/jellyfin | user `voodoo` (owner); libraries Film/Serie TV/Musica on `/data/media/*`; Italian metadata |
| Seerr | 5055 | ghcr.io/seerr-team/seerr | replaced Jellyseerr (merged 2026); `init: true`, `user: PUID`; → Radarr/Sonarr HD-1080p |
| Sonarr / Radarr / Lidarr | 8989 / 7878 / 8686 | linuxserver | forms login admin; roots `/data/media/{tv,movies,music}`; qBittorrent client |
| Bazarr | 6767 | linuxserver | linked to Sonarr/Radarr; language profiles still to set (user) |
| Prowlarr | 9696 | linuxserver | apps Sonarr/Radarr/Lidarr fullSync; FlareSolverr proxy on tag `flaresolverr`; **indexers: user must add** |
| FlareSolverr | 8191 | ghcr.io/flaresolverr/flaresolverr | HOST=127.0.0.1 |
| qBittorrent | 8080 / 6881 | linuxserver | categories tv/movies/music → `/data/torrents/<cat>`; seeding off (`QBIT_MAX_RATIO`=0, pause on completion); upload limit `QBIT_UP_LIMIT_KIB` (250) — phone Wi-Fi TX is only ~17 Mbit/s |
| Unpackerr | (5656 web) | ghcr.io/unpackerr/unpackerr | conf `unpackerr.conf`; it adds its own settings to the file |
| Recyclarr | — | ghcr.io/recyclarr/recyclarr:**8** | no `latest` tag; quality definitions only |

Not in Docker: Samba (host), AdGuard Home + Tailscale (easy-server project).

## provision.py does (in order)
Jellyfin `network.xml` LocalNetworkSubnets (LAN + Tailscale; the first-run wizard only works from
"local" networks) and Italian metadata in `system.xml` (restart if changed) → qBittorrent prefs,
categories, admin login (first run uses the temp password from `docker compose logs`) →
Sonarr/Radarr/Lidarr login, root folder, download client (fields filled from the API schema) →
Prowlarr tag/proxy/apps → Bazarr `config.yaml` (only if changed) → Unpackerr → Recyclarr →
Seerr Radarr/Sonarr (only if Seerr was set up in the browser) → Sonarr/Radarr/Lidarr "MediaBrowser"
notification to Jellyfin (key `Servarr`, updateLibrary on import; waits for Jellyfin `/health`) → Homepage files + `homepage-keys.env`
(600) incl. a Jellyfin API key `Homepage` inserted into `jellyfin.db` with Jellyfin **stopped**.

## Hard-won quirks
- qBittorrent 5 login: success = HTTP **204** empty body; wrong password = **401** (403 = banned).
- Jellyfin 10.11 rejects `X-Emby-Token`; use `Authorization: MediaBrowser Token="..."`;
  Homepage jellyfin widget needs `version: 2`.
- Seerr API: `X-Api-Key` from `/srv/arr/config/seerr/settings.json` → `main.apiKey`.
- Bazarr API key: `auth.apikey` in its `config.yaml`; auth password stored as md5.
- Servarr API v3 (Sonarr/Radarr), v1 (Lidarr/Prowlarr); keys in `<app>/config.xml`.
- Host networking chosen because Nura's nftables reload would wipe Docker's iptables rules.
- `jellyseerr` config dir left in `/srv/arr/config/jellyseerr` (deletion was blocked; harmless).

## Verified end-to-end (2026-11-20)
Seerr request (Foundation S01) → Sonarr → qBittorrent → import with hardlinks (18.8 GB, no double space)
→ Jellyfin (needed a rescan; now automatic via the notification). Indexers added by user: LimeTorrents, The Pirate Bay.

## Verification
- Ports: `for p in 3001 5055 6767 7878 8080 8096 8686 8989 9696; do curl -s -o /dev/null -w "%{http_code}" http://192.168.1.17:$p/; done` (200/302/307 ok; .NET apps need ~1–2 min after start).
- Homepage screenshot: `nix-shell -p chromium --run 'chromium --headless=new --no-sandbox --disable-gpu --window-size=1440,900 --virtual-time-budget=25000 --screenshot=<png> http://192.168.1.17:3001/'` → all dots green.
- Samba: `smbclient -L //192.168.1.17 -A <authfile>` (build authfile from secrets.env, delete after).

## Plan status (user's numbering)
1. admin credentials ✓ 2. wiring ✓ 3. Samba ✓ 4. Homepage ✓ (+Jellyfin/Seerr widgets)
5. **next**: NAS status on the phone's framebuffer dashboard (`easy-server/dashboard/easy_dashboard.py`:
   services up/down, downloads, disk) — keep the existing visual style.
6. Update **notifications only** (Diun) + one-command update with config backup first and rollback;
   config backup goes to the **PC**, not the server. User rejected blind auto-updates.
7. Telegram bot (notifications: download done, disk full, server offline, updates) — needs the user
   to create a bot with BotFather and give the token (store it in secrets.env, not in chat if possible).
Also open: Prowlarr indexers + Bazarr languages (user), family accounts (Jellyfin/Seerr/Samba) when
asked, File Browser (offered, no decision), Raspberry move later (OpenMediaVault/CasaOS can import compose).
Legal note is in README: use with own/free content.
