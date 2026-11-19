#!/bin/sh
# Prepara l'host (Alpine/Nura) per la suite: utente, cartelle, firewall, Docker.
# Da lanciare come root sull'host, dalla cartella del progetto copiata lì.
set -eu

. ./.env
. ./secrets.env

# utente di servizio proprietario di dati e configurazioni
if ! getent group arr >/dev/null; then addgroup -g "$PGID" arr; fi
if ! getent passwd arr >/dev/null; then
	adduser -D -H -s /sbin/nologin -u "$PUID" -G arr arr
fi

# struttura dati: download e libreria sullo stesso filesystem (hardlink)
for d in torrents/tv torrents/movies torrents/music media/tv media/movies media/music; do
	mkdir -p "$DATA/$d"
done
for app in prowlarr qbittorrent unpackerr sonarr radarr lidarr bazarr recyclarr \
	jellyfin jellyseerr homepage; do
	mkdir -p "$CONFIG/$app"
done
chown -R "$PUID:$PGID" "$CONFIG" "$DATA"

# cartelle di rete (Samba): gruppi "nas" (tutti) e "nasadmin" (scrittura su Media)
apk add -q samba
for g in nas nasadmin; do getent group "$g" >/dev/null || addgroup "$g"; done
if ! getent passwd "$ADMIN_USER" >/dev/null; then
	adduser -D -H -s /sbin/nologin -G nas "$ADMIN_USER"
fi
addgroup "$ADMIN_USER" nasadmin 2>/dev/null || true
mkdir -p /srv/share/condivisa
chown "$PUID:$PGID" /srv/share/condivisa
install -Dm644 samba/smb.conf /etc/samba/smb.conf
testparm -s >/dev/null
printf '%s\n%s\n' "$ADMIN_PASSWORD" "$ADMIN_PASSWORD" | smbpasswd -s -a "$ADMIN_USER" >/dev/null
rc-update add samba default >/dev/null
rc-service samba restart

# firewall (nftables di Nura): porte web dalla rete di casa, torrent in ingresso.
# Da Tailscale è già tutto aperto.
install -Dm644 host/nftables-arr.nft /etc/nftables.d/62_arr.nft
nft -c -f /etc/nftables.nft
rc-service nftables reload

# Docker senza gestione del firewall: i servizi usano la rete dell'host
install -Dm644 host/docker-daemon.json /etc/docker/daemon.json
rc-update add docker default >/dev/null
rc-service docker restart
