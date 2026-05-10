import hashlib
import hmac
import json
import re
import urllib.error
import urllib.request
from urllib.parse import urljoin

from config import load_config


def _verify_pbkdf2_sha512(password, salt_hex, hash_hex, iterations=400000):
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(hash_hex)
    computed = hashlib.pbkdf2_hmac("sha512", password.encode("utf-8"), salt, iterations, dklen=len(expected))
    return hmac.compare_digest(computed, expected)


def _verify_pbkdf2_sha1(password, salt_hex, hash_hex, iterations=1000):
    salt = bytes.fromhex(salt_hex)
    expected = bytes.fromhex(hash_hex)
    computed = hashlib.pbkdf2_hmac("sha1", password.encode("utf-8"), salt, iterations, dklen=len(expected))
    return hmac.compare_digest(computed, expected)


PHC_RE = re.compile(
    r"^\$(?P<id>[^$\s]+)"
    r"(\$(?P<params>[^$\s]+))?"
    r"(\$(?P<salt>[^$\s]+))?"
    r"(\$(?P<hash>[^$\s]+))?"
    r"$"
)


def verify_password_db(password, password_hash_str):
    if not password_hash_str or not password:
        return False

    m = PHC_RE.match(password_hash_str.strip())
    if not m:
        return False

    alg_id = m.group("id")
    params_str = m.group("params")
    salt_hex = m.group("salt")
    hash_val = m.group("hash")

    if not salt_hex or not hash_val:
        return False

    iterations = 400000
    if params_str and "iterations=" in params_str:
        for part in params_str.split(","):
            if part.startswith("iterations="):
                try:
                    iterations = int(part.split("=", 1)[1])
                except (ValueError, IndexError):
                    pass

    if alg_id == "PBKDF2-SHA512":
        return _verify_pbkdf2_sha512(password, salt_hex, hash_val, iterations)
    elif alg_id == "PBKDF2":
        return _verify_pbkdf2_sha1(password, salt_hex, hash_val, iterations)
    elif alg_id in ("SHA1", "SHA1-HASH"):
        hash_input = (password + salt_hex).encode("utf-8")
        computed = hashlib.sha1(hash_input).hexdigest()
        return hmac.compare_digest(computed, hash_val)
    else:
        try:
            return _verify_pbkdf2_sha512(password, salt_hex, hash_val, iterations)
        except Exception:
            return False


def authenticate_api(username, password):
    config = load_config()
    jellyfin_url = config.get("jellyfin_url", "http://localhost:8096")
    url = urljoin(jellyfin_url.rstrip("/") + "/", "Users/AuthenticateByName")

    try:
        data = json.dumps({"Username": username, "Pw": password}).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={
                "Content-Type": "application/json",
                "X-Emby-Authorization": (
                    'MediaBrowser Client="Jellyfin Viewer", Device="Web", '
                    'DeviceId="jellyfin-viewer", Version="1.0.0"'
                ),
            },
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=10) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            return {
                "success": True,
                "user_id": result.get("User", {}).get("Id"),
                "username": result.get("User", {}).get("Name"),
                "access_token": result.get("AccessToken"),
            }
    except urllib.error.HTTPError as e:
        if e.code == 401:
            return {"success": False, "error": "Identifiants invalides"}
        return {"success": False, "error": f"Erreur API Jellyfin: {e.code}"}
    except Exception as e:
        return {"success": False, "error": f"Impossible de contacter Jellyfin: {e}"}


def authenticate_db(username, password):
    from db import get_users

    users = get_users()
    for user in users:
        if user.get("Username", "").lower() == username.lower():
            pw_hash = user.get("Password") or user.get("PasswordHash") or ""
            if not pw_hash:
                return {"success": False, "error": "Utilisateur sans mot de passe stocké"}
            if verify_password_db(password, pw_hash):
                return {
                    "success": True,
                    "user_id": user["Id"],
                    "username": user["Username"],
                }
            return {"success": False, "error": "Mot de passe incorrect"}

    return {"success": False, "error": "Utilisateur introuvable"}


def authenticate(username, password):
    config = load_config()
    jellyfin_url = config.get("jellyfin_url", "")

    if jellyfin_url:
        result = authenticate_api(username, password)
        if result["success"]:
            return result
        if "Impossible de contacter Jellyfin" not in result.get("error", ""):
            return result

    return authenticate_db(username, password)
