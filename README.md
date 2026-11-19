# attaccateARR

Suite *arr (NAS multimediale) da installare su **easy-server** (il Redmi Note 8 con Nura,
vedi `~/Projects/easy-server`), con una configurazione Docker Compose riproducibile,
da poter spostare un domani su un Raspberry Pi o un mini PC.

## Stato: progettazione (19 nov 2026)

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
| Jellyseerr | pagina dove chiedere un film o una serie, che poi gli *arr cercano |

Flusso tipico: chiedi un titolo (Jellyseerr) → Sonarr/Radarr lo cercano tramite Prowlarr →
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
