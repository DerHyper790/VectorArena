"""Account sessions and optional Firebase identity / Firestore persistence."""
import hashlib
import hmac
import json
import os
import re
import secrets
import sqlite3
import time
import urllib.error
import urllib.request
from pathlib import Path

FIREBASE_KEY = os.getenv("FIREBASE_WEB_API_KEY", "")
CLOUD = os.getenv("VECTOR_FIRESTORE", "") == "1"
_firestore = None


def init(db):
    if CLOUD and not FIREBASE_KEY:
        raise RuntimeError("VECTOR_FIRESTORE benötigt FIREBASE_WEB_API_KEY.")
    db.execute("""CREATE TABLE IF NOT EXISTS accounts (
        email TEXT PRIMARY KEY, account_id TEXT UNIQUE NOT NULL, salt BLOB,
        password_hash BLOB, role TEXT NOT NULL DEFAULT 'player')""")
    db.execute("""CREATE TABLE IF NOT EXISTS auth_sessions (
        token_hash TEXT PRIMARY KEY, email TEXT NOT NULL, expires REAL NOT NULL)""")
    db.commit()


def hash_token(token):
    return hashlib.sha256(token.encode()).hexdigest()


def password_hash(password, salt):
    return hashlib.scrypt(password.encode(), salt=salt, n=16384, r=8, p=1, dklen=32)


def validate(email, password):
    if not isinstance(email, str) or not re.fullmatch(r"[^\s@]{1,64}@[^\s@]{1,190}\.[^\s@]{2,30}", email):
        raise ValueError("Bitte eine gültige E-Mail-Adresse eingeben.")
    if not isinstance(password, str) or not 8 <= len(password) <= 128:
        raise ValueError("Das Passwort muss 8 bis 128 Zeichen lang sein.")
    return email.strip().lower()


def firebase_identity(email, password, register):
    action = "signUp" if register else "signInWithPassword"
    url = f"https://identitytoolkit.googleapis.com/v1/accounts:{action}?key={FIREBASE_KEY}"
    req = urllib.request.Request(url, data=json.dumps(dict(email=email, password=password, returnSecureToken=True)).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=12) as res:
            data = json.load(res)
        return data["localId"]
    except urllib.error.HTTPError:
        raise ValueError("Anmeldung fehlgeschlagen oder Konto bereits vorhanden.") from None
    except (OSError, KeyError, ValueError):
        raise ValueError("Anmeldedienst momentan nicht erreichbar.") from None


def authenticate(db, email, password, register=False):
    email = validate(email, password)
    if FIREBASE_KEY:
        uid = firebase_identity(email, password, register)
        account_id = "firebase_" + uid
        row = db.execute("SELECT account_id FROM accounts WHERE email=?", (email,)).fetchone()
        if row and row[0] != account_id:
            raise ValueError("Kontokonfiguration stimmt nicht überein.")
        if not row:
            db.execute("INSERT INTO accounts(email,account_id) VALUES (?,?)", (email, account_id))
        client = firestore()
        if client:
            doc = client.collection("playerRoles").document(uid).get()
            role = (doc.to_dict() or {}).get("role", "player")
            if role not in ("player", "developer", "admin"):
                role = "player"
            db.execute("UPDATE accounts SET role=? WHERE email=?", (role, email))
    elif register:
        salt = secrets.token_bytes(16)
        account_id = "local_" + secrets.token_hex(16)
        try:
            db.execute("INSERT INTO accounts(email,account_id,salt,password_hash) VALUES (?,?,?,?)",
                       (email, account_id, salt, password_hash(password, salt)))
        except sqlite3.IntegrityError:
            raise ValueError("Dieses Konto existiert bereits.") from None
    else:
        row = db.execute("SELECT account_id,salt,password_hash FROM accounts WHERE email=?", (email,)).fetchone()
        salt = row[1] if row and row[1] else bytes(16)
        candidate = password_hash(password, salt)
        if not row or not row[2] or not hmac.compare_digest(candidate, row[2]):
            raise ValueError("E-Mail oder Passwort falsch.")
    token = secrets.token_urlsafe(32)
    db.execute("DELETE FROM auth_sessions WHERE email=?", (email,))
    db.execute("INSERT INTO auth_sessions VALUES (?,?,?)", (hash_token(token), email, time.time()+30*86400))
    db.execute("DELETE FROM auth_sessions WHERE expires < ?", (time.time(),))
    db.commit()
    return token


def resolve(db, token):
    return db.execute("""SELECT a.account_id,a.email,a.role FROM auth_sessions s
        JOIN accounts a ON a.email=s.email WHERE s.token_hash=? AND s.expires>?""",
        (hash_token(token), time.time())).fetchone()


def firestore():
    global _firestore
    if not CLOUD:
        return None
    if _firestore is None:
        import firebase_admin
        from firebase_admin import firestore as fs
        if not firebase_admin._apps:
            firebase_admin.initialize_app()
        _firestore = fs.client()
    return _firestore


def cloud_load(key):
    client = firestore()
    if not client:
        return None
    doc = client.collection("playerProfiles").document(key).get()
    return doc.to_dict() if doc.exists else None


def cloud_save(key, profile):
    client = firestore()
    if client:
        client.collection("playerProfiles").document(key).set(profile)


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description="Lokale Kontorollen verwalten")
    parser.add_argument("action", choices=["role"])
    parser.add_argument("email")
    parser.add_argument("role", choices=["player", "developer", "admin"])
    args = parser.parse_args()
    path = os.getenv("VECTOR_DB", str(Path(__file__).with_name("profiles.sqlite3")))
    if FIREBASE_KEY and CLOUD:
        import firebase_admin
        from firebase_admin import auth
        firestore()
        user = auth.get_user_by_email(args.email)
        firestore().collection("playerRoles").document(user.uid).set({"role":args.role})
    with sqlite3.connect(path) as db:
        init(db)
        cur = db.execute("UPDATE accounts SET role=? WHERE email=?", (args.role, args.email.lower()))
        if not cur.rowcount and not (FIREBASE_KEY and CLOUD):
            raise SystemExit("Konto muss zuerst registriert sein.")
    print("Rolle aktualisiert. Bestehende Spielsitzung neu anmelden.")
