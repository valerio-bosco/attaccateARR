# Operazioni

## Indirizzi utili
| Cosa | Da casa | Da ovunque (Tailscale) |
|------|---------|------------------------|
| Pagina iniziale | http://192.168.1.17:3001 | http://easy-server:3001 |
| Guardare (Jellyfin) | http://192.168.1.17:8096 | http://easy-server:8096 |
| Chiedere (Seerr) | http://192.168.1.17:5055 | http://easy-server:5055 |
| Cartelle di rete | `smb://192.168.1.17/Media`, `/Condivisa` | `smb://easy-server/...` |

Credenziali di amministrazione: `secrets.env` sul PC.

## Collegarsi alle cartelle di rete
- **Windows:** Esplora file → barra dell'indirizzo → `\\192.168.1.17\Condivisa`.
- **macOS:** Finder → Vai → Connessione al server → `smb://192.168.1.17/Condivisa`.
- **Linux (NixOS):** nel file manager `smb://192.168.1.17/Condivisa`.
- **iPhone:** app File → `···` → Connetti al server → `smb://easy-server` (con Tailscale acceso).
- `Media` è in sola lettura per chi non è amministratore: la libreria la gestiscono gli *arr.

## Aggiungere una persona di casa
1. **Jellyfin:** Dashboard → Utenti → `+`. Scegli quali librerie vede.
2. **Seerr:** Impostazioni → Utenti → "Importa utenti Jellyfin". Decidi se le sue richieste partono
   da sole o le approvi tu (permesso "Approvazione automatica").
3. **Cartelle di rete (facoltativo):** chiedi a Claude di aggiungerla a Samba (gruppo `nas`).

## Deploy e configurazione
Dal PC, nella cartella del progetto:
```sh
# variabili per raggiungere easy-server (chiave SSH del progetto easy-server)
E=~/Projects/easy-server/work/ssh
export ARR_HOST=easy@192.168.1.17
export ARR_SSH_OPTS="-i $E/id_ed25519 -o IdentitiesOnly=yes -o UserKnownHostsFile=$E/known_hosts"
export SUDO_PASS=...            # solo finché sudo chiede la password

scripts/deploy.sh               # aggiorna i file e (ri)avvia i container
scripts/deploy.sh setup         # + prepara host (utenti, cartelle, Samba, firewall, Docker)
scripts/deploy.sh provision     # + ricollega i programmi (sicuro da rilanciare)
```

## Controllare che tutto funzioni
- La pagina iniziale: tutti i pallini verdi.
- Sul server: `cd /opt/attaccateARR && sudo docker compose ps` (tutti `running`).
- Log di un programma: `sudo docker compose logs --tail 50 sonarr`.

## Spegnere e riaccendere il server

### Spegnere
Il modo corretto è da terminale (chiude i programmi e salva i database):
```sh
ssh -t easy@easy-server sudo poweroff
```
- Il **tasto di accensione** del telefono è usato dalla dashboard sullo schermo e non spegne il sistema.
- Tenerlo premuto ~10 secondi spegne di colpo, come staccare la corrente: da usare solo se il
  server non risponde più (piccolo rischio di rovinare i database dei programmi).

### Cosa succede mentre è spento
| Cosa | Effetto |
|------|---------|
| **DNS (AdGuard)** | i dispositivi con Tailscale acceso usano il server come DNS: se è l'unico nameserver configurato in Tailscale, **perdono Internet** (i nomi dei siti non si risolvono). Soluzioni: un nameserver di riserva in Tailscale (es. `1.1.1.1`), oppure `sudo tailscale down` sul dispositivo finché il server è spento |
| Jellyfin, Seerr, cartelle di rete, Homepage | non raggiungibili |
| Download | in pausa; ripartono da soli alla riaccensione |
| Accesso da fuori (Tailscale) | il server risulta offline |

### Riaccendere
- Premere il **tasto di accensione** finché compare il logo.
- Attaccare il telefono spento alla corrente **non** basta: mostra l'animazione di ricarica e non
  avvia il sistema. Quindi dopo un blackout lungo che scarica la batteria va riacceso a mano.

### Cosa riparte da solo
Wi-Fi (stesso IP `192.168.1.17`, MAC fisso), modem e firmware Wi-Fi, firewall, SSH, Tailscale,
AdGuard Home, Samba, la dashboard sullo schermo, Docker e tutti i container
(`restart: unless-stopped`).

Serve qualche minuto: i programmi .NET (Sonarr, Radarr, Lidarr, Prowlarr) e Jellyfin impiegano
1-2 minuti a partire sul telefono.

### Controllo dopo la riaccensione
1. Homepage (`http://easy-server:3001`): tutti i pallini verdi.
2. Se qualcosa resta rosso: `ssh easy@easy-server` e poi
   `cd /opt/attaccateARR && sudo docker compose ps` / `sudo docker compose up -d`.

## Aggiornamenti
Gli aggiornamenti **non** sono automatici, per scelta: un programma aggiornato da solo può
rompere il collegamento con gli altri. Piano (in costruzione):
1. Un servizio controlla ogni settimana se ci sono nuove versioni e lo notifica.
2. L'aggiornamento si lancia a mano: prima salva le configurazioni, poi
   `docker compose pull && docker compose up -d`, e se qualcosa non va si torna indietro.

## Problemi comuni
| Sintomo | Causa probabile | Cosa fare |
|---------|-----------------|-----------|
| Pagina che non si apre subito dopo un riavvio | i programmi .NET impiegano ~1 minuto a partire | aspettare |
| Pallino rosso in Homepage | container fermo | `sudo docker compose up -d <nome>` |
| Un film scaricato non compare in Jellyfin | download non finito o non ancora importato (Sonarr/Radarr avvisano Jellyfin da soli dopo l'import) | Radarr/Sonarr → Attività; Jellyfin → Dashboard → Librerie → Scansiona |
| Video che va a scatti | il dispositivo chiede una conversione | usare un'app/dispositivo che riproduce il formato (direct play) |
| Spazio finito | 43 GB interni | cancellare da Radarr/Sonarr ("elimina anche i file") o aggiungere una microSD |

## Spostare tutto su un'altra macchina
1. Installare Docker (e Samba) sulla nuova macchina.
2. Adattare `.env` (percorsi, `DOCKER_GID`, nomi per Homepage) e, se il sistema non è Alpine,
   la cartella `host/`.
3. Copiare `/srv/arr/config` dal vecchio server al nuovo (e `/srv/arr/data` se si vuole la libreria).
4. `scripts/deploy.sh setup` e poi `scripts/deploy.sh provision`.
