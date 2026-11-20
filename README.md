# attaccateARR

Suite *arr (NAS multimediale) da installare su **easy-server** (il Redmi Note 8 con Nura,
vedi `~/Projects/easy-server`), con una configurazione Docker Compose riproducibile,
da poter spostare un domani su un Raspberry Pi o un mini PC.

## Stato: suite collegata (19 nov 2026)

**Documentazione completa in [`docs/`](docs/README.md)**: architettura, componenti, operazioni.

## Accesso
- Utente e password di amministrazione in `secrets.env` (sul PC, fuori da git; copiato sull'host
  con permessi 600). Valgono per Sonarr, Radarr, Lidarr, Prowlarr, Bazarr e qBittorrent.
- Jellyfin e Seerr hanno account propri (uno per persona): procedura iniziale dal browser.

## Collegamenti (`scripts/provision.py`, rilanciabile)
- qBittorrent: download in `/data/torrents/{tv,movies,music}` per categoria; niente condivisione dopo il download (`QBIT_MAX_RATIO=0`).
- Sonarr/Radarr/Lidarr: libreria in `/data/media/{tv,movies,music}`, qBittorrent come client.
- Prowlarr: indexer sincronizzati su Sonarr/Radarr/Lidarr; FlareSolverr per gli indexer con tag `flaresolverr`.
- Bazarr: collegato a Sonarr e Radarr. Unpackerr: controlla i download dei tre *arr.
- Recyclarr: dimensioni di qualità (TRaSH Guides) per serie e film, sincronizzate ogni giorno.
- Da fare a mano: scegliere gli indexer in Prowlarr, profili lingua in Bazarr.

Deploy: `scripts/deploy.sh [setup|provision]` (vedi intestazione dello script).

## Cartelle di rete (Samba, installato sull'host)
- `\\192.168.1.17\Media` (o `smb://easy-server/Media`): libreria, sola lettura; scrittura solo
  per il gruppo `nasadmin`.
- `\\192.168.1.17\Condivisa`: cartella libera (`/srv/share/condivisa`).
- Accesso con l'utente di `secrets.env`. I file creati appartengono all'utente `arr`.
- Configurazione in `samba/smb.conf`; utenti e gruppi (`nas`, `nasadmin`) creati da `host/setup.sh`.

## Struttura del progetto
- `compose.yaml`: tutti i servizi, rete dell'host (niente NAT di Docker).
- `.env.example` → `.env`: percorsi, utente, fuso orario. È l'unico file da cambiare per un'altra macchina.
- `host/`: preparazione dell'host Alpine/Nura (utente `arr` 1100, cartelle, firewall, `daemon.json` di Docker).
- `scripts/deploy.sh [setup]`: copia su `/opt/attaccateARR` dell'host e fa `docker compose up -d`.

## Servizi e porte
| Servizio | Porta | Note |
|----------|-------|------|
| Homepage | 3001 | pagina iniziale con i link |
| Jellyfin | 8096 | media server |
| Seerr | 5055 | richieste (ex Jellyseerr/Overseerr) |
| Sonarr | 8989 | serie |
| Radarr | 7878 | film |
| Lidarr | 8686 | musica |
| Bazarr | 6767 | sottotitoli |
| Prowlarr | 9696 | indexer |
| qBittorrent | 8080 (web), 6881 (torrent) | client di download |
| FlareSolverr | 8191 | solo locale, lo usa Prowlarr |
| Unpackerr, Recyclarr | — | lavorano in background |

Readarr (libri) escluso: progetto abbandonato nel 2025.

## Su easy-server
- Docker supportato dal kernel (namespace, cgroup, overlayfs, veth, bridge, NAT come moduli);
  pacchetti `docker` e `docker-cli-compose` disponibili.
- Spazio: 43 GB liberi sulla memoria interna. Slot microSD attivo nel kernel: è la via per la libreria.
- Niente accelerazione video hardware: Jellyfin deve riprodurre i file così come sono (direct play),
  la conversione al volo sarebbe troppo lenta.
- Accesso da fuori casa già pronto tramite Tailscale.

## Cos'è un NAS
Un computer sempre acceso, con dei dischi, che rende disponibili file e servizi
agli altri dispositivi di casa (PC, TV, telefono).

## Cos'è la suite *arr
Un insieme di programmi che automatizzano una libreria multimediale. Ognuno fa una cosa:

| Programma | Ruolo |
|-----------|-------|
| Sonarr | serie TV: tiene la lista di quello che vuoi, cerca le puntate, le rinomina e le archivia |
| Radarr | come Sonarr, per i film |
| Lidarr / Readarr | come Sonarr, per musica / libri |
| Prowlarr | gestisce le "fonti" di ricerca (indexer) e le passa agli altri *arr |
| Bazarr | scarica i sottotitoli |
| qBittorrent / SABnzbd | il programma che scarica davvero (torrent / Usenet) |
| Jellyfin (o Plex) | il "Netflix di casa": guardi la libreria da TV, telefono, browser |
| Seerr (ex Jellyseerr) | pagina dove chiedere un film o una serie, che poi gli *arr cercano |

Flusso tipico: chiedi un titolo (Seerr) → Sonarr/Radarr lo cercano tramite Prowlarr →
qBittorrent lo scarica → Sonarr/Radarr lo spostano e rinominano nella libreria → Jellyfin lo mostra.

## Come si installa di solito
- Linux + Docker Compose: un file che descrive tutti i servizi, facile da replicare su un'altra macchina.
- Una sola cartella dati (es. `/data/torrents` e `/data/media`) sullo stesso disco, così i file
  si "spostano" senza copiarli (hardlink) e senza occupare il doppio dello spazio.

## Hardware (da valutare)
- Raspberry Pi 5 + disco USB: consuma poco, ma fatica a convertire i video al volo (transcoding).
- Mini PC con Intel N100: consuma poco e converte i video bene; spesso la scelta migliore.

## Nota legale
Gli *arr sono strumenti legali. Scaricare film, serie o musica protetti da diritto d'autore senza
averne i diritti in Italia è illegale. Da usare con contenuti propri o liberamente distribuibili.

## Pagina iniziale (Homepage)
`http://easy-server:3001` — configurazione in `homepage/` (copiata da `provision.py`).
Risorse del server, spazio dell'archivio, stato dei container (gruppo `docker` dell'host,
`DOCKER_GID` in `.env`) e widget di Sonarr, Radarr, Lidarr, Bazarr, qBittorrent, Prowlarr.
Le chiavi API arrivano da `${CONFIG}/homepage-keys.env` (scritto da `provision.py`, permessi 600).
I link usano il nome `easy-server` (risolto da Tailscale/MagicDNS). Anteprima: `docs/homepage.png`.
