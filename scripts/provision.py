#!/usr/bin/env python3
"""Wire the *arr stack together through the apps' own APIs.

Runs on the host, as root, from the project directory (/opt/attaccateARR).
Idempotent: what is already configured is left alone.

  - admin login (forms) on Sonarr, Radarr, Lidarr, Prowlarr, qBittorrent, Bazarr
  - qBittorrent: download folders and categories
  - Sonarr/Radarr/Lidarr: library root folder + qBittorrent as download client
  - Prowlarr: FlareSolverr proxy, Sonarr/Radarr/Lidarr as synced apps
  - Bazarr: Sonarr/Radarr connections
  - Unpackerr, Recyclarr: config files with the API keys

Secrets come from secrets.env (ADMIN_USER, ADMIN_PASSWORD).
"""

import hashlib
import http.cookiejar
import json
import os
import re
import sqlite3
import subprocess
import sys
import time
import uuid
from datetime import datetime, timezone
import urllib.error
import urllib.parse
import urllib.request

os.chdir(os.path.dirname(os.path.abspath(__file__)) + "/..")

ENV = {}
for name in (".env", "secrets.env"):
    with open(name) as f:
        for line in f:
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                ENV[k] = v

CONFIG = ENV["CONFIG"]
USER, PASSWORD = ENV["ADMIN_USER"], ENV["ADMIN_PASSWORD"]
QBIT = "http://localhost:8080"

ARRS = {
    # name: (port, api version, category field, category, root folder)
    "sonarr": (8989, "v3", "tvCategory", "tv", "/data/media/tv"),
    "radarr": (7878, "v3", "movieCategory", "movies", "/data/media/movies"),
    "lidarr": (8686, "v1", "musicCategory", "music", "/data/media/music"),
}


def log(msg):
    print(f"[provision] {msg}", flush=True)


def api_key(app):
    with open(f"{CONFIG}/{app}/config.xml") as f:
        return re.search(r"<ApiKey>(.*?)</ApiKey>", f.read()).group(1)


class Arr:
    """Minimal client for the Servarr API (Sonarr, Radarr, Lidarr, Prowlarr)."""

    def __init__(self, name, port, version):
        self.name = name
        self.base = f"http://localhost:{port}/api/{version}"
        self.key = api_key(name)

    def call(self, method, path, body=None):
        data = None if body is None else json.dumps(body).encode()
        req = urllib.request.Request(self.base + path, data=data, method=method,
                                     headers={"X-Api-Key": self.key,
                                              "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            raise RuntimeError(f"{self.name} {method} {path}: {e.code} {e.read()[:300]!r}")
        return json.loads(raw) if raw else None

    def wait(self):
        for _ in range(60):
            try:
                self.call("GET", "/system/status")
                return
            except (OSError, RuntimeError):
                time.sleep(5)
        raise RuntimeError(f"{self.name} non risponde")

    def set_login(self):
        host = self.call("GET", "/config/host")
        if host.get("authenticationMethod") == "forms" and host.get("username") == USER:
            return
        host.update(authenticationMethod="forms", authenticationRequired="enabled",
                    username=USER, password=PASSWORD, passwordConfirmation=PASSWORD)
        self.call("PUT", f"/config/host/{host['id']}", host)
        log(f"{self.name}: accesso con utente {USER}")

    def from_schema(self, kind, implementation, values, **extra):
        """Build a resource from the app's schema, filling fields by name."""
        schema = next(s for s in self.call("GET", f"/{kind}/schema")
                      if s["implementation"] == implementation)
        names = {f["name"] for f in schema["fields"]}
        missing = set(values) - names
        if missing:
            raise RuntimeError(f"{self.name} {kind}: campi sconosciuti {missing}; disponibili {sorted(names)}")
        for f in schema["fields"]:
            if f["name"] in values:
                f["value"] = values[f["name"]]
        schema.update(extra)
        return schema


def qbit_session():
    jar = http.cookiejar.CookieJar()
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
    opener.addheaders = [("Referer", QBIT)]

    def login(user, password):
        body = urllib.parse.urlencode({"username": user, "password": password}).encode()
        try:
            with opener.open(QBIT + "/api/v2/auth/login", body, timeout=30) as r:
                # qBittorrent 5 answers 204 with no body, older versions 200 "Ok."
                return r.status == 204 or r.read() == b"Ok."
        except urllib.error.HTTPError as e:
            if e.code in (401, 403):    # wrong password (403: too many attempts)
                return False
            raise

    if login(USER, PASSWORD):
        return opener, False
    logs = subprocess.run(["docker", "compose", "logs", "qbittorrent"],
                          capture_output=True, text=True).stdout
    temp = re.findall(r"temporary password is provided for this session: (\S+)", logs)
    if not temp or not login("admin", temp[-1]):
        raise RuntimeError("qBittorrent: impossibile entrare (né admin né password temporanea)")
    return opener, True


def qbit_post(opener, path, fields):
    body = urllib.parse.urlencode(fields).encode()
    with opener.open(QBIT + "/api/v2" + path, body, timeout=30) as r:
        return r.read()


def setup_qbittorrent():
    opener, first = qbit_session()
    prefs = {
        "save_path": "/data/torrents",
        "temp_path_enabled": False,
        "auto_tmm_enabled": True,             # category decides the folder
        "web_ui_username": USER,
        "web_ui_password": PASSWORD,
        "bypass_local_auth": False,
        "max_ratio_enabled": True,            # stop seeding (0 = right after download)
        "max_ratio": float(ENV.get("QBIT_MAX_RATIO", "0")),
        "max_ratio_act": 0,                   # pause
        "up_limit": int(ENV.get("QBIT_UP_LIMIT_KIB", "0")) * 1024,
    }
    qbit_post(opener, "/app/setPreferences", {"json": json.dumps(prefs)})
    with opener.open(QBIT + "/api/v2/torrents/categories", timeout=30) as r:
        existing = json.loads(r.read())
    for cat in ("tv", "movies", "music"):
        if cat not in existing:
            qbit_post(opener, "/torrents/createCategory",
                      {"category": cat, "savePath": f"/data/torrents/{cat}"})
    log("qBittorrent: cartelle, categorie e accesso" + (" (primo accesso)" if first else ""))


def setup_arr(name):
    port, ver, cat_field, cat, root = ARRS[name]
    a = Arr(name, port, ver)
    a.wait()
    a.set_login()

    if not any(r["path"].rstrip("/") == root for r in a.call("GET", "/rootfolder")):
        body = {"path": root}
        if name == "lidarr":
            body.update(name="Musica",
                        defaultQualityProfileId=a.call("GET", "/qualityprofile")[0]["id"],
                        defaultMetadataProfileId=a.call("GET", "/metadataprofile")[0]["id"])
        a.call("POST", "/rootfolder", body)
        log(f"{name}: libreria in {root}")

    if not any(c["implementation"] == "QBittorrent" for c in a.call("GET", "/downloadclient")):
        dc = a.from_schema("downloadclient", "QBittorrent",
                           {"host": "localhost", "port": 8080, "username": USER,
                            "password": PASSWORD, cat_field: cat},
                           name="qBittorrent", enable=True, priority=1)
        a.call("POST", "/downloadclient", dc)
        log(f"{name}: qBittorrent come client di download (categoria {cat})")
    return a


def setup_prowlarr(arrs):
    p = Arr("prowlarr", 9696, "v1")
    p.wait()
    p.set_login()

    tags = {t["label"]: t["id"] for t in p.call("GET", "/tag")}
    if "flaresolverr" not in tags:
        tags["flaresolverr"] = p.call("POST", "/tag", {"label": "flaresolverr"})["id"]
    if not any(x["implementation"] == "FlareSolverr" for x in p.call("GET", "/indexerProxy")):
        proxy = p.from_schema("indexerProxy", "FlareSolverr",
                              {"host": "http://localhost:8191/"},
                              name="FlareSolverr", tags=[tags["flaresolverr"]])
        p.call("POST", "/indexerProxy", proxy)
        log("prowlarr: FlareSolverr per gli indexer con tag 'flaresolverr'")

    have = {x["implementation"] for x in p.call("GET", "/applications")}
    for name, a in arrs.items():
        impl = name.capitalize()
        if impl in have:
            continue
        port = ARRS[name][0]
        app = p.from_schema("applications", impl,
                            {"prowlarrUrl": "http://localhost:9696",
                             "baseUrl": f"http://localhost:{port}", "apiKey": a.key},
                            name=impl, syncLevel="fullSync")
        p.call("POST", "/applications", app)
        log(f"prowlarr: sincronizza gli indexer con {impl}")


def setup_bazarr(arrs):
    path = f"{CONFIG}/bazarr/config/config.yaml"
    with open(path) as f:
        text = original = f.read()

    def set_key(section, key, value):
        """Set `key: value` inside a top-level `section:` of Bazarr's YAML."""
        nonlocal text
        pattern = rf"(^{section}:\n(?:[ ]+.*\n)*?[ ]+{key}:)[^\n]*"
        new, n = re.subn(pattern, lambda m: f"{m.group(1)} {value}", text, count=1, flags=re.M)
        if not n:
            raise RuntimeError(f"bazarr: chiave {section}.{key} non trovata")
        text = new

    for app in ("sonarr", "radarr"):
        set_key(app, "apikey", arrs[app].key)
        set_key(app, "ip", "localhost")
        set_key(app, "port", str(ARRS[app][0]))
        set_key("general", f"use_{app}", "true")
    set_key("auth", "type", "form")
    set_key("auth", "username", USER)
    set_key("auth", "password", hashlib.md5(PASSWORD.encode()).hexdigest())

    if text == original:
        return
    with open(path, "w") as f:
        f.write(text)
    subprocess.run(["docker", "compose", "restart", "bazarr"], check=True,
                   capture_output=True)
    log("bazarr: collegato a Sonarr e Radarr, accesso con utente")


def write_if_changed(path, content):
    try:
        with open(path) as f:
            if f.read() == content:
                return False
    except OSError:
        pass
    with open(path, "w") as f:
        f.write(content)
    os.chown(path, int(ENV["PUID"]), int(ENV["PGID"]))
    return True


def setup_unpackerr(arrs):
    # Unpackerr adds its own settings to the file, so only check our part is there
    path = f"{CONFIG}/unpackerr/unpackerr.conf"
    try:
        with open(path) as f:
            current = f.read()
        if all(a.key in current for a in arrs.values()):
            return
    except OSError:
        pass
    conf = "".join(f'[[{n}]]\n  url = "http://localhost:{ARRS[n][0]}"\n  api_key = "{a.key}"\n'
                   f'  paths = ["/data/torrents"]\n\n' for n, a in arrs.items())
    if write_if_changed(f"{CONFIG}/unpackerr/unpackerr.conf", conf):
        subprocess.run(["docker", "compose", "restart", "unpackerr"], check=True,
                       capture_output=True)
        log("unpackerr: controlla i download di Sonarr, Radarr e Lidarr")


def setup_recyclarr(arrs):
    conf = f"""# Profili di qualità consigliati (TRaSH Guides), sincronizzati ogni giorno.
sonarr:
  serie:
    base_url: http://localhost:8989
    api_key: {arrs['sonarr'].key}
    quality_definition:
      type: series

radarr:
  film:
    base_url: http://localhost:7878
    api_key: {arrs['radarr'].key}
    quality_definition:
      type: movie
"""
    if write_if_changed(f"{CONFIG}/recyclarr/recyclarr.yml", conf):
        log("recyclarr: dimensioni di qualità di serie e film")


def bazarr_key():
    with open(f"{CONFIG}/bazarr/config/config.yaml") as f:
        m = re.search(r"^auth:\n(?:[ ]+.*\n)*?[ ]+apikey:\s*(\S+)", f.read(), re.M)
    return m.group(1) if m else ""


def setup_homepage(arrs):
    changed = False
    src = "homepage"
    for name in sorted(os.listdir(src)):
        with open(os.path.join(src, name)) as f:
            changed |= write_if_changed(f"{CONFIG}/homepage/{name}", f.read())
    keys = {
        "HOMEPAGE_VAR_SONARR_KEY": arrs["sonarr"].key,
        "HOMEPAGE_VAR_RADARR_KEY": arrs["radarr"].key,
        "HOMEPAGE_VAR_LIDARR_KEY": arrs["lidarr"].key,
        "HOMEPAGE_VAR_PROWLARR_KEY": api_key("prowlarr"),
        "HOMEPAGE_VAR_BAZARR_KEY": bazarr_key(),
        "HOMEPAGE_VAR_JELLYFIN_KEY": jellyfin_key(),
        "HOMEPAGE_VAR_SEERR_KEY": seerr_key(),
        "HOMEPAGE_VAR_ADMIN_USER": USER,
        "HOMEPAGE_VAR_ADMIN_PASSWORD": PASSWORD,
    }
    env = "".join(f"{k}={v}\n" for k, v in keys.items())
    keys_path = f"{CONFIG}/homepage-keys.env"
    if write_if_changed(keys_path, env):
        os.chmod(keys_path, 0o600)
        changed = True
    if changed:
        subprocess.run(["docker", "compose", "up", "-d", "--force-recreate", "homepage"],
                       check=True, capture_output=True)
        log("homepage: pagina iniziale con widget dei servizi")


def setup_jellyfin_network():
    """Tell Jellyfin which subnets are local, so setup works from LAN and Tailscale."""
    path = f"{CONFIG}/jellyfin/network.xml"
    try:
        with open(path) as f:
            text = original = f.read()
    except OSError:
        return  # Jellyfin not started yet
    subnets = [x for x in ENV.get("LOCAL_SUBNETS", "").split(",") if x]
    block = "  <LocalNetworkSubnets>\n" + "".join(
        f"    <string>{x}</string>\n" for x in subnets) + "  </LocalNetworkSubnets>\n"
    text = re.sub(r"  <LocalNetworkSubnets>.*?</LocalNetworkSubnets>\n|  <LocalNetworkSubnets />\n",
                  "", text, flags=re.S)
    text = text.replace("</NetworkConfiguration>", block + "</NetworkConfiguration>")
    changed = text != original
    if changed:
        with open(path, "w") as f:
            f.write(text)
        log(f"jellyfin: reti locali {', '.join(subnets)}")

    # default metadata language for every library: Italian
    path = f"{CONFIG}/jellyfin/system.xml"
    with open(path) as f:
        text = original = f.read()
    for tag, value in (("PreferredMetadataLanguage", "it"), ("MetadataCountryCode", "IT")):
        text = re.sub(rf"<{tag}>[^<]*</{tag}>", f"<{tag}>{value}</{tag}>", text)
    if text != original:
        with open(path, "w") as f:
            f.write(text)
        log("jellyfin: metadati in italiano")
        changed = True
    if changed:
        subprocess.run(["docker", "compose", "restart", "jellyfin"], check=True, capture_output=True)


def jellyfin_key(name="Homepage"):
    """API key for Homepage, created in Jellyfin's database if missing."""
    db = f"{CONFIG}/jellyfin/data/data/jellyfin.db"
    if not os.path.exists(db):
        return ""
    with sqlite3.connect(db) as c:
        row = c.execute("SELECT AccessToken FROM ApiKeys WHERE Name = ?", (name,)).fetchone()
    if row:
        return row[0]
    token = uuid.uuid4().hex
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S.%f") + "0"
    # write with Jellyfin stopped, so its database is not in use
    subprocess.run(["docker", "compose", "stop", "jellyfin"], check=True, capture_output=True)
    try:
        with sqlite3.connect(db) as c:
            c.execute("INSERT INTO ApiKeys (DateCreated, DateLastActivity, Name, AccessToken) "
                      "VALUES (?, ?, ?, ?)", (now, now, name, token))
    finally:
        subprocess.run(["docker", "compose", "start", "jellyfin"], check=True, capture_output=True)
    wait_jellyfin()
    log(f"jellyfin: chiave API '{name}'")
    return token


def wait_jellyfin():
    """Jellyfin takes a couple of minutes to start on the phone."""
    for _ in range(60):
        try:
            with urllib.request.urlopen("http://localhost:8096/health", timeout=5) as r:
                if r.read() == b"Healthy":
                    return
        except OSError:
            pass
        time.sleep(5)
    raise RuntimeError("jellyfin non riparte")


def seerr_key():
    try:
        with open(f"{CONFIG}/seerr/settings.json") as f:
            return json.load(f)["main"]["apiKey"]
    except (OSError, KeyError, ValueError):
        return ""


def seerr_call(method, path, body=None):
    req = urllib.request.Request(
        f"http://localhost:5055/api/v1{path}", method=method,
        data=None if body is None else json.dumps(body).encode(),
        headers={"X-Api-Key": seerr_key(), "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        raw = r.read()
    return json.loads(raw) if raw else None


def pick_profile(arr, prefer):
    profiles = arr.call("GET", "/qualityprofile")
    for want in prefer:
        for p in profiles:
            if p["name"] == want:
                return p
    return profiles[0]


def setup_seerr(arrs):
    """Send Seerr requests to Radarr (films) and Sonarr (series)."""
    if not seerr_key():
        log("seerr: non ancora configurato dal browser, salto")
        return
    common = {"hostname": "localhost", "useSsl": False, "baseUrl": "", "is4k": False,
              "isDefault": True, "syncEnabled": True, "preventSearch": False, "tags": []}
    if not seerr_call("GET", "/settings/radarr"):
        r = arrs["radarr"]
        prof = pick_profile(r, ["HD-1080p", "HD - 720p/1080p", "Any"])
        seerr_call("POST", "/settings/radarr", dict(
            common, name="Radarr", port=7878, apiKey=r.key,
            activeProfileId=prof["id"], activeProfileName=prof["name"],
            activeDirectory=ARRS["radarr"][4], minimumAvailability="released",
            externalUrl="http://easy-server:7878"))
        log(f"seerr: film → Radarr (profilo {prof['name']})")
    if not seerr_call("GET", "/settings/sonarr"):
        so = arrs["sonarr"]
        prof = pick_profile(so, ["HD-1080p", "HD - 720p/1080p", "Any"])
        seerr_call("POST", "/settings/sonarr", dict(
            common, name="Sonarr", port=8989, apiKey=so.key,
            activeProfileId=prof["id"], activeProfileName=prof["name"],
            activeDirectory=ARRS["sonarr"][4],
            activeAnimeProfileId=prof["id"], activeAnimeProfileName=prof["name"],
            activeAnimeDirectory=ARRS["sonarr"][4],
            seriesType="standard", animeSeriesType="anime", enableSeasonFolders=True,
            animeTags=[], externalUrl="http://easy-server:8989"))
        log(f"seerr: serie → Sonarr (profilo {prof['name']})")


def setup_jellyfin_notify(arrs):
    """Sonarr/Radarr/Lidarr tell Jellyfin to rescan when they import a file."""
    key = jellyfin_key("Servarr")
    if not key:
        return
    wait_jellyfin()
    for name, a in arrs.items():
        if any(n["implementation"] == "MediaBrowser" for n in a.call("GET", "/notification")):
            continue
        n = a.from_schema("notification", "MediaBrowser",
                          {"host": "localhost", "port": 8096, "useSsl": False,
                           "apiKey": key, "notify": False, "updateLibrary": True},
                          name="Jellyfin", onDownload=True, onUpgrade=True, onRename=True,
                          onSeriesDelete=True, onEpisodeFileDelete=True,
                          onMovieDelete=True, onMovieFileDelete=True,
                          onTrackRetag=True, onReleaseImport=True)
        allowed = {k for k in n if not k.startswith("on")} | {
            k for k in n if k.startswith("on") and n.get("supports" + k[0].upper() + k[1:], True)}
        n = {k: v for k, v in n.items() if k in allowed}
        a.call("POST", "/notification", n)
        log(f"{name}: aggiorna la libreria di Jellyfin dopo ogni import")


def setup_jellyfin_libraries():
    """No trickplay/chapter images: ffmpeg would keep the phone's CPU busy for hours."""
    token = jellyfin_key("Homepage")
    if not token:
        return
    wait_jellyfin()
    hdr = {"Authorization": f'MediaBrowser Token="{token}"', "Content-Type": "application/json"}

    def jf(method, path, body=None):
        req = urllib.request.Request("http://localhost:8096" + path, method=method, headers=hdr,
                                     data=None if body is None else json.dumps(body).encode())
        with urllib.request.urlopen(req, timeout=60) as r:
            raw = r.read()
        return json.loads(raw) if raw else None

    off = {"EnableTrickplayImageExtraction": False, "ExtractTrickplayImagesDuringLibraryScan": False,
           "EnableChapterImageExtraction": False, "ExtractChapterImagesDuringLibraryScan": False}
    for lib in jf("GET", "/Library/VirtualFolders"):
        opts = lib.get("LibraryOptions") or {}
        if all(opts.get(k) is False for k in off):
            continue
        opts.update(off)
        jf("POST", "/Library/VirtualFolders/LibraryOptions", {"Id": lib["ItemId"], "LibraryOptions": opts})
        log(f"jellyfin: niente anteprime trickplay/capitoli in '{lib['Name']}'")


def main():
    setup_jellyfin_network()
    setup_qbittorrent()
    arrs = {name: setup_arr(name) for name in ARRS}
    setup_prowlarr(arrs)
    setup_bazarr(arrs)
    setup_unpackerr(arrs)
    setup_recyclarr(arrs)
    setup_seerr(arrs)
    setup_jellyfin_notify(arrs)
    setup_jellyfin_libraries()
    setup_homepage(arrs)
    log("fatto")


if __name__ == "__main__":
    try:
        main()
    except RuntimeError as e:
        log(f"ERRORE: {e}")
        sys.exit(1)
