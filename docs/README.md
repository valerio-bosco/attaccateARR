# Documentazione di attaccateARR

attaccateARR è un NAS casalingo "fatto in casa": una raccolta di programmi open source,
descritta in pochi file di configurazione, che oggi gira su **easy-server** (un Redmi Note 8
con Linux) e domani si può spostare su un Raspberry Pi o un mini PC.

## Da dove partire
| Documento | Cosa spiega |
|-----------|-------------|
| [architettura.md](architettura.md) | Come è fatto il sistema: blocchi, flusso di un download, cartelle, rete, sicurezza |
| [componenti.md](componenti.md) | Ogni programma: cosa fa, perché è stato scelto, alternative, documentazione ufficiale |
| [operazioni.md](operazioni.md) | Come si usa e si mantiene: deploy, utenti, cartelle di rete, aggiornamenti, problemi |

## Glossario
| Termine | Significato |
|---------|-------------|
| **NAS** | Computer sempre acceso che mette file e servizi a disposizione della rete di casa |
| **Container** | Un programma "impacchettato" con tutto quello che gli serve; gira isolato dal sistema |
| **Immagine** | Il "pacchetto" da cui nasce un container (es. `lscr.io/linuxserver/sonarr`) |
| **Docker Compose** | Un file (`compose.yaml`) che descrive tutti i container insieme; un comando li avvia |
| **Indexer** | Un sito/servizio dove si cercano i contenuti; Prowlarr li gestisce |
| **Download client** | Il programma che scarica davvero (qui qBittorrent) |
| **API / chiave API** | Il modo in cui i programmi si parlano tra loro; la chiave è la "password" per farlo |
| **Hardlink** | Un secondo nome per lo stesso file: "spostare" dal download alla libreria senza copiare |
| **Porta** | Il numero con cui si raggiunge un servizio sullo stesso computer (es. `:8989` = Sonarr) |
| **SMB / Samba** | Il protocollo delle cartelle di rete (quello di Windows); Samba è il server su Linux |
| **Tailscale** | Rete privata cifrata tra i tuoi dispositivi: raggiungi il NAS da fuori senza aprire il router |
| **Direct play** | Il video arriva al dispositivo così com'è, senza essere convertito dal server |
| **Transcoding** | Conversione del video al volo; pesante, il telefono non ce la fa |
