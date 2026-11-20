# Architettura

## Il quadro generale

```
                ┌──────────────────── easy-server (Nura / Alpine Linux) ────────────────────┐
                │                                                                            │
 Telefono,      │   Seerr ──richiesta──▶ Sonarr / Radarr / Lidarr ──cerca──▶ Prowlarr         │
 PC, TV  ──────▶│     (5055)               (8989 / 7878 / 8686)              (9696)           │
 (casa o        │                               │                              │              │
  Tailscale)    │                               │ "scarica questo"             ▼              │
                │                               ▼                         FlareSolverr        │
                │                          qBittorrent ──▶ /data/torrents    (8191)           │
                │                            (8080)              │                            │
                │                                                │ Unpackerr estrae           │
                │                                                ▼                            │
                │   Sonarr/Radarr/Lidarr spostano e rinominano ──▶ /data/media                │
                │   Bazarr aggiunge i sottotitoli ───────────────▶       │                    │
                │   Recyclarr imposta la qualità consigliata              │                   │
                │                                                         ▼                   │
                │   Jellyfin (8096) mostra la libreria ◀──────────────────┘                   │
                │                                                                            │
                │   Homepage (3001): pagina iniziale    Samba (445): cartelle di rete         │
                │   AdGuard Home (53/80): DNS            Tailscale: accesso da fuori           │
                └────────────────────────────────────────────────────────────────────────────┘
```

## Il percorso di un film, passo per passo
1. Chiedi il film in **Seerr** (dal telefono, dal PC, da fuori casa con Tailscale).
2. Seerr lo passa a **Radarr**, che lo aggiunge alla lista dei desiderati.
3. Radarr chiede a **Prowlarr** di cercarlo sugli indexer configurati
   (se un indexer è protetto da Cloudflare, Prowlarr passa da **FlareSolverr**).
4. Radarr sceglie il risultato migliore secondo il profilo di qualità
   (impostato da **Recyclarr** con le regole delle TRaSH Guides) e lo manda a **qBittorrent**
   con la categoria `movies`.
5. qBittorrent scarica in `/data/torrents/movies`. Se il file è compresso, **Unpackerr** lo estrae.
6. A download finito Radarr crea il file in `/data/media/movies/Titolo (Anno)/` con un **hardlink**
   (nessuna copia, nessuno spazio in più) e lo rinomina in modo ordinato.
7. **Bazarr** cerca i sottotitoli e li mette accanto al film.
8. Radarr avvisa **Jellyfin** ("aggiorna la libreria"): il film compare in pochi secondi, con
   locandina e trama. Lo guardi da TV/telefono/browser. (Senza questo avviso Jellyfin se ne
   accorgerebbe solo alla scansione periodica, dopo ore.)
9. qBittorrent smette subito di condividere il file (impostazione `QBIT_MAX_RATIO=0`): il Wi-Fi in
   uscita del telefono resta libero per lo streaming.

## Cartelle
```
/srv/arr/
├── config/            impostazioni di ogni programma (piccole, da salvare)
│   ├── sonarr/ radarr/ lidarr/ prowlarr/ bazarr/ qbittorrent/
│   ├── jellyfin/ seerr/ homepage/ unpackerr/ recyclarr/
│   └── homepage-keys.env    chiavi API per Homepage (generato, permessi 600)
└── data/              tutto il resto (grande)
    ├── torrents/{tv,movies,music}   download in corso e completati
    └── media/{tv,movies,music}      la libreria vera e propria
/srv/share/condivisa   cartella di rete libera
/opt/attaccateARR      copia del progetto sull'host (compose, script, config)
```
**Perché `torrents` e `media` stanno sotto la stessa `data`:** l'hardlink funziona solo dentro lo
stesso filesystem. Se fossero su dischi diversi, ogni film verrebbe copiato e occuperebbe il doppio.
Per lo stesso motivo tutti i container vedono la stessa cartella come `/data`.

Tutti i file appartengono all'utente di servizio `arr` (uid/gid 1100), così ogni programma
può leggere e scrivere quello degli altri.

## Rete
- **Rete dell'host (`network_mode: host`).** I container usano direttamente la rete del telefono:
  non c'è la rete interna di Docker, i servizi si parlano su `localhost`. È stata scelta perché il
  firewall di Nura (nftables) cancella le regole che Docker aggiungerebbe ad ogni riavvio; così
  Docker non tocca il firewall (`"iptables": false` in `host/docker-daemon.json`).
- **Firewall.** Di base blocca tutto in ingresso. Sono aperte: dalla rete di casa le pagine web
  dei servizi, Samba (445) e il DNS di AdGuard (53); da chiunque la porta torrent 6881;
  da Tailscale tutto. Regole in `host/nftables-arr.nft`.
- **Da fuori casa** si passa solo da Tailscale: niente porte aperte sul router, niente esposto su Internet.
- **Nomi.** `easy-server` funziona sui dispositivi con Tailscale (MagicDNS). Dalla rete di casa
  senza Tailscale si usa l'indirizzo `192.168.1.17` (fisso, grazie al MAC fisso del telefono).

## Sicurezza
- Un utente amministratore unico (`secrets.env`, generato a caso, mai in git né in chat) protegge
  gli strumenti di gestione: Sonarr, Radarr, Lidarr, Prowlarr, Bazarr, qBittorrent, Samba.
- Jellyfin e Seerr hanno account personali: uno per ogni persona di casa.
- SSH sul server solo con chiave.
- Homepage legge lo stato dei container dal socket di Docker in sola lettura: è comodo ma dà a
  Homepage la possibilità di vedere tutto quello che gira; per questo non è esposta su Internet.

## Portabilità (dal telefono al Raspberry)
Cambiano solo due cose:
- `.env`: percorsi, utente, `DOCKER_GID` della nuova macchina, nomi per Homepage.
- `host/`: preparazione specifica del sistema (oggi Alpine/Nura con OpenRC e nftables;
  su Raspberry Pi OS sarebbero `apt`, `systemd` e un firewall diverso).
`compose.yaml`, `scripts/provision.py`, `homepage/` e `samba/smb.conf` restano uguali.
Le configurazioni in `/srv/arr/config` si copiano così come sono.

## Limiti di easy-server
| Limite | Conseguenza |
|--------|-------------|
| 43 GB liberi (memoria interna) | pochi film; la libreria va cancellata spesso. Lo slot microSD funziona |
| CPU da telefono, niente accelerazione video | Jellyfin deve fare direct play, niente conversione al volo |
| 3,5 GB di RAM | tutto acceso usa ~1,7 GB: c'è margine, ma non per molto altro |
| Solo Wi-Fi | download e streaming dipendono dal segnale (ora -55 dBm, 5 GHz: buono) |
| Batteria sempre al 100% | da gestire con presa smart o driver di carica (vedi easy-server) |
