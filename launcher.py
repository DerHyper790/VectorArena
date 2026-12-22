"""Vector Arena Windows launcher. The game itself runs in the browser."""
import ctypes
import hashlib
import json
import os
import re
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
import time
import urllib.parse
import urllib.request
import webbrowser
from pathlib import Path

ROOT = Path(__file__).resolve().parent
VERSION = (ROOT / "version.txt").read_text(encoding="utf-8-sig").strip()
DATA = Path(os.getenv("LOCALAPPDATA", str(Path.home()))) / "VectorArena"
DATA.mkdir(parents=True, exist_ok=True)
SETTINGS = DATA / "launcher-settings.json"
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def read_settings():
    defaults = {"game_url": "", "github_repo": "", "auto_update": True}
    for path in (ROOT / "launcher-config.json", SETTINGS):
        try:
            defaults.update(json.loads(path.read_text(encoding="utf-8-sig")))
        except (OSError, ValueError):
            pass
    return defaults


def version_tuple(v):
    if not re.fullmatch(r"v?\d+\.\d+\.\d+", v):
        raise ValueError("Versionsnummer muss x.y.z sein.")
    return tuple(map(int, v.lstrip("v").split(".")))


def request(url, limit):
    req = urllib.request.Request(url, headers={"User-Agent": "VectorArena-Launcher/" + VERSION,
                                               "Accept": "application/vnd.github+json"})
    with urllib.request.urlopen(req, timeout=30) as res:
        data = res.read(limit+1)
    if len(data) > limit:
        raise ValueError("Download ist zu groß.")
    return data


def check_release(repo):
    if not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+", repo):
        raise ValueError("GitHub-Repository muss Besitzer/Name sein.")
    release = json.loads(request("https://api.github.com/repos/" + repo + "/releases/latest", 1000000))
    if version_tuple(release["tag_name"]) <= version_tuple(VERSION):
        return None
    assets = {a["name"]: a for a in release["assets"]}
    exe = assets.get("VectorArena.exe")
    sums = assets.get("SHA256SUMS")
    if not exe or not sums:
        raise ValueError("Release enthält keine vollständigen Update-Dateien.")
    prefix = "https://github.com/" + repo.lower() + "/releases/download/"
    if not all(a["browser_download_url"].lower().startswith(prefix) for a in (exe, sums)):
        raise ValueError("Ungültige Download-Adresse.")
    manifest = request(sums["browser_download_url"], 65536).decode("ascii")
    match = re.search(r"(?m)^([a-fA-F0-9]{64})\s+\*?VectorArena\.exe\s*$", manifest)
    if not match:
        raise ValueError("Prüfsumme fehlt.")
    return exe["browser_download_url"], match.group(1).lower(), release["tag_name"]


def install_update(release):
    if not getattr(sys, "frozen", False) or os.name != "nt":
        raise ValueError("Updates sind für die Windows-EXE verfügbar.")
    url, expected, _ = release
    target = Path(sys.executable).resolve()
    staging = target.with_name(target.name + ".new")
    data = request(url, 200 * 1024 * 1024)
    if hashlib.sha256(data).hexdigest() != expected:
        raise ValueError("Prüfsumme stimmt nicht. Update wurde verworfen.")
    staging.write_bytes(data)
    helper_dir = Path(tempfile.mkdtemp(prefix="vector-update-"))
    helper = helper_dir / "Updater.exe"
    shutil.copy2(target, helper)
    subprocess.Popen([str(helper), "--apply-update", str(target), str(staging), str(os.getpid())],
                     creationflags=NO_WINDOW, cwd=str(helper_dir))


def apply_update(target, staging, pid):
    if os.name != "nt":
        return
    target, staging = Path(target), Path(staging)
    if staging != target.with_name(target.name + ".new"):
        return
    # The one-file bootloader can retain the executable briefly after the child exits.
    for _ in range(120):
        try:
            os.replace(staging, target)
            subprocess.Popen([str(target)], cwd=str(target.parent))
            return
        except PermissionError:
            time.sleep(.5)
        except OSError:
            time.sleep(.5)
    (DATA / "update-error.txt").write_text("Update konnte nicht installiert werden. Datei: " + str(staging),
                                           encoding="utf-8")


def serve_local():
    os.environ.setdefault("VECTOR_DB", str(DATA / "profiles.sqlite3"))
    if getattr(sys, "stdout", None) is None:
        sys.stdout = open(DATA / "server.log", "a", encoding="utf-8", buffering=1)
    if getattr(sys, "stderr", None) is None:
        sys.stderr = sys.stdout
    import server
    server.serve()


def valid_url(value):
    p = urllib.parse.urlparse(value)
    return bool(p.hostname and not p.username and not p.password and
                (p.scheme == "https" or (p.scheme == "http" and p.hostname in ("localhost", "127.0.0.1"))))


def gui():
    from launcher_ui import run
    run(sys.modules[__name__])


def self_test(output):
    import urllib.error
    import server
    from http.server import ThreadingHTTPServer
    httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.Handler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()
    base = "http://127.0.0.1:" + str(httpd.server_port)
    def post(path, body):
        req = urllib.request.Request(base + path, data=json.dumps(body).encode(),
                                     headers={"Content-Type":"application/json","X-Vector-Version":VERSION})
        with urllib.request.urlopen(req, timeout=10) as res:
            return json.load(res)
    try:
        token = post("/api/auth/register", {"email":"smoke@example.com", "password":"test-password"})["token"]
        view = post("/api/tick", {"token":token, "move":[0,0], "actions":[]})
        with urllib.request.urlopen(base+"/assets/skin_nova.svg", timeout=10) as res:
            assert res.status == 200
        assert view["role"] == "player" and view["profile"]["level"] == 1
        user = server.USERS[server.digest(token)]
        user["role"] = "developer"
        server.command(user, {"action":"dev_start"})
        server.command(user, {"action":"dev_grant", "value":"pump"})
        room = server.ROOMS[user["room"]]
        assert room["dev"] and len(room["actors"]) == 5
        assert any(v and v.startswith("pump@") for v in room["actors"][user["id"]]["inv"])
        server.royale.simulate(room, time.monotonic(), .03, vars(server))
        Path(output).write_text(json.dumps({"version":VERSION, "account":True,
                    "cosmetics":len(view["items"]), "assets":True, "dev":True}), encoding="utf-8")
    finally:
        httpd.shutdown()
        httpd.server_close()
        server.DB.close()


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--serve":
        serve_local()
    elif len(sys.argv) == 5 and sys.argv[1] == "--apply-update":
        apply_update(sys.argv[2], sys.argv[3], sys.argv[4])
    elif len(sys.argv) > 2 and sys.argv[1] == "--self-test":
        os.environ["VECTOR_DB"] = ":memory:"
        self_test(sys.argv[2])
    else:
        gui()
