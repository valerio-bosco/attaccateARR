# Componenti

Per ogni programma: cosa fa, perché è qui, cosa si poteva usare al suo posto, dove sta la sua
configurazione e dove leggere la documentazione ufficiale. Le immagini Docker sono quasi tutte
di [LinuxServer.io](https://docs.linuxserver.io/): un gruppo che mantiene immagini uniformi
(stesse variabili `PUID`/`PGID`/`TZ`, aggiornamenti regolari, supporto ARM).

## Richieste e visione

### Jellyfin — porta 8096
- **Cosa fa:** il "Netflix di casa". Organizza film, serie e musica con copertine e trame,
  ricorda dove eri arrivato, ha app per TV, telefono e browser. Un account per persona.
- **Perché:** completamente libero e gratuito, nessun account esterno.
- **Alternative:** Plex (più rifinito, ma account online e funzioni a pagamento), Emby.
- **Config:** `/srv/arr/config/jellyfin`. Vede la libreria in sola lettura (`/data/media`).
- **Aggiornamento della libreria:** Sonarr, Radarr e Lidarr lo avvisano dopo ogni import
  (collegamento "Emby / Jellyfin" con la chiave API `Servarr`), così i contenuti compaiono subito.
  Una seconda chiave, `Homepage`, serve al widget della pagina iniziale.
- **Docs:** <https://jellyfin.org/docs/>

### Seerr — porta 5055
- **Cosa fa:** la pagina dove chiunque in casa chiede un film o una serie; la richiesta va a
  Radarr/Sonarr. Gli utenti sono quelli di Jellyfin; puoi far partire le richieste da sole o approvarle.
- **Perché:** nel 2026 Jellyseerr e Overseerr si sono uniti in Seerr; i vecchi progetti non sono
  più aggiornati (Overseerr archiviato il 15/02/2026).
- **Config:** `/srv/arr/config/seerr`.
- **Docs:** <https://docs.seerr.dev/>

## Librerie (gli "*arr")
Sonarr, Radarr e Lidarr sono fratelli (stessa base di codice, progetto "Servarr"): tengono una
lista di quello che vuoi, cercano tramite Prowlarr, mandano a qBittorrent, poi rinominano e
archiviano. Docs comuni: <https://wiki.servarr.com/>

| Programma | Porta | Cosa gestisce | Libreria |
|-----------|-------|---------------|----------|
| **Sonarr** | 8989 | serie TV, episodio per episodio | `/data/media/tv` |
| **Radarr** | 7878 | film | `/data/media/movies` |
| **Lidarr** | 8686 | musica (artisti e album) | `/data/media/music` |

- **Escluso:** Readarr (libri), progetto abbandonato nel 2025.
- **Config:** `/srv/arr/config/<nome>` (il file `config.xml` contiene la chiave API).

### Bazarr — porta 6767
- **Cosa fa:** cerca e scarica i sottotitoli per quello che hanno Sonarr e Radarr.
- **Da fare a mano:** scegliere le lingue (profilo lingua) e i siti di sottotitoli.
- **Config:** `/srv/arr/config/bazarr/config/config.yaml`.
- **Docs:** <https://wiki.bazarr.media/>

### Recyclarr — senza interfaccia
- **Cosa fa:** ogni giorno applica a Sonarr e Radarr le impostazioni di qualità consigliate dalle
  [TRaSH Guides](https://trash-guides.info/) (una guida della comunità su come configurare bene gli *arr).
  Per ora imposta le "dimensioni di qualità" (quanto deve pesare un file per ogni risoluzione).
- **Config:** `/srv/arr/config/recyclarr/recyclarr.yml`.
- **Nota:** l'immagine non ha l'etichetta `latest`: si usa la versione principale (`:8`).
- **Docs:** <https://recyclarr.dev/>

## Ricerca e download

### Prowlarr — porta 9696
- **Cosa fa:** gestisce gli indexer (dove si cerca) in un posto solo e li passa da sé a Sonarr,
  Radarr e Lidarr ("sincronizzazione completa").
- **Da fare a mano:** aggiungere gli indexer che vuoi usare. A quelli protetti da Cloudflare va
  dato il tag `flaresolverr`.
- **Docs:** <https://wiki.servarr.com/prowlarr>

### FlareSolverr — porta 8191 (solo interno)
- **Cosa fa:** alcuni siti mostrano una verifica "sei umano?" di Cloudflare; FlareSolverr apre
  la pagina con un browser nascosto e passa il risultato a Prowlarr.
- **Docs:** <https://github.com/FlareSolverr/FlareSolverr>

### qBittorrent — porta 8080 (web), 6881 (torrent)
- **Cosa fa:** scarica. Le categorie `tv`, `movies`, `music` decidono la cartella
  (`/data/torrents/<categoria>`). Finito il download smette subito di condividere (`QBIT_MAX_RATIO=0`
  in `.env`; il Wi-Fi in uscita del telefono serve allo streaming, e condividere = distribuire).
- **Alternative:** Transmission, Deluge; SABnzbd se si usa Usenet invece dei torrent.
- **Docs:** <https://github.com/qbittorrent/qBittorrent/wiki>

### Unpackerr — senza interfaccia
- **Cosa fa:** se un download è un archivio (`.rar`, `.zip`), lo estrae perché gli *arr possano importarlo.
- **Config:** `/srv/arr/config/unpackerr/unpackerr.conf`.
- **Docs:** <https://unpackerr.zip/>

## Il resto del NAS

### Homepage — porta 3001
- **Cosa fa:** la pagina iniziale: link a tutto, stato dei servizi, numeri di ogni programma,
  CPU, RAM e spazio disco. Si configura con file YAML (`homepage/`), non si programma.
- **Alternative:** Homarr, Dashy, Heimdall; o un sistema NAS completo (CasaOS, OpenMediaVault)
  quando si passerà a un Raspberry.
- **Docs:** <https://gethomepage.dev/>

### Samba — porta 445 (installato sull'host, non in Docker)
- **Cosa fa:** le cartelle di rete `Media` (libreria, sola lettura) e `Condivisa`.
  Funziona con Windows, macOS, Linux, l'app File dell'iPhone e molte TV.
- **Perché sull'host:** è un servizio di sistema, semplice e stabile da installare con il gestore
  di pacchetti; su un Raspberry si fa allo stesso modo.
- **Config:** `samba/smb.conf` → `/etc/samba/smb.conf`.
- **Docs:** <https://www.samba.org/samba/docs/>

### Già presenti su easy-server (progetto easy-server)
- **Tailscale:** accesso da fuori casa — <https://tailscale.com/kb>
- **AdGuard Home:** blocco pubblicità via DNS — <https://github.com/AdguardTeam/AdGuardHome/wiki>
- **Docker:** <https://docs.docker.com/compose/>

## File del progetto
| File | Ruolo |
|------|-------|
| `compose.yaml` | tutti i container |
| `.env.example` → `.env` | parametri della macchina |
| `secrets.env` | utente e password amministratore (solo sul PC e sul server, mai in git) |
| `host/` | preparazione del sistema (utente, cartelle, Samba, firewall, Docker) |
| `homepage/` | configurazione della pagina iniziale |
| `samba/smb.conf` | cartelle di rete |
| `scripts/deploy.sh` | copia sul server e avvia |
| `scripts/provision.py` | collega i programmi tra loro tramite le loro API (rilanciabile) |
