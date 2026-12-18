"""Web Push без сторонних библиотек: подпись VAPID (RFC 8292) и шифрование сообщения aes128gcm (RFC 8291).

Нужен только пакет cryptography (он уже есть в requirements для HTTPS). Ключ сервера хранится в папке данных
(vapid_private.pem) и создаётся при первом обращении. Сообщение уходит в push-службу браузера (Google, Mozilla, Apple),
поэтому серверу нужен выход в интернет, а сайту — HTTPS (иначе браузер не даст подписаться).
"""
import base64
import json
import os
import struct
import time
import urllib.error
import urllib.request
from urllib.parse import urlsplit

from cryptography.hazmat.primitives import hashes, hmac, serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

SUBJECT = "mailto:master@turntables.local"     # контакт для push-службы; адрес почты пользователей не используется


def b64u(data):
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(text):
    text = str(text)
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def load_key(data_dir):
    """Ключ VAPID сервера: читается из файла, при первом запуске создаётся."""
    path = os.path.join(data_dir, "vapid_private.pem")
    if os.path.exists(path):
        with open(path, "rb") as f:
            return serialization.load_pem_private_key(f.read(), password=None)
    key = ec.generate_private_key(ec.SECP256R1())
    os.makedirs(data_dir, exist_ok=True)
    with open(path, "wb") as f:
        f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    return key


def public_key(key):
    """Открытый ключ в виде, который ждёт браузер (applicationServerKey): 65 байт, base64url."""
    return b64u(key.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint))


def _hmac(key, data):
    h = hmac.HMAC(key, hashes.SHA256())
    h.update(data)
    return h.finalize()


def vapid_header(key, endpoint):
    """Authorization: vapid t=<JWT ES256>, k=<открытый ключ>."""
    parts = urlsplit(endpoint)
    claims = {"aud": f"{parts.scheme}://{parts.netloc}", "exp": int(time.time()) + 12 * 3600, "sub": SUBJECT}
    head = b64u(json.dumps({"typ": "JWT", "alg": "ES256"}, separators=(",", ":")).encode())
    body = b64u(json.dumps(claims, separators=(",", ":")).encode())
    der = key.sign(f"{head}.{body}".encode(), ec.ECDSA(hashes.SHA256()))
    r, s = decode_dss_signature(der)
    sig = b64u(r.to_bytes(32, "big") + s.to_bytes(32, "big"))
    return f"vapid t={head}.{body}.{sig}, k={public_key(key)}"


def encrypt(payload, p256dh, auth, _ephemeral=None, _salt=None):      # _ephemeral, _salt — только для проверки по RFC
    """Шифрование содержимого для одного подписчика (RFC 8291, кодирование aes128gcm, одна запись)."""
    ua_public = unb64u(p256dh)
    auth_secret = unb64u(auth)
    ephemeral = _ephemeral or ec.generate_private_key(ec.SECP256R1())
    as_public = ephemeral.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    ua_key = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), ua_public)
    shared = ephemeral.exchange(ec.ECDH(), ua_key)
    prk_key = _hmac(auth_secret, shared)
    ikm = _hmac(prk_key, b"WebPush: info\x00" + ua_public + as_public + b"\x01")
    salt = _salt or os.urandom(16)
    prk = _hmac(salt, ikm)
    cek = _hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]
    nonce = _hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12]
    cipher = AESGCM(cek).encrypt(nonce, payload + b"\x02", None)      # \x02 — последняя (единственная) запись
    return salt + struct.pack("!I", 4096) + bytes([len(as_public)]) + as_public + cipher


def send(key, sub, data, ttl=90, topic=None, urgency="high", timeout=8):
    """Отправить одно сообщение. Возвращает HTTP-код push-службы (201 — принято; 404/410 — подписка устарела)."""
    body = encrypt(json.dumps(data, ensure_ascii=False).encode(), sub["p256dh"], sub["auth"])
    headers = {"Authorization": vapid_header(key, sub["endpoint"]), "Content-Encoding": "aes128gcm",
               "Content-Type": "application/octet-stream", "TTL": str(ttl), "Urgency": urgency}
    if topic:
        headers["Topic"] = topic        # новое сообщение с той же темой заменяет недоставленное старое
    req = urllib.request.Request(sub["endpoint"], data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except (urllib.error.URLError, OSError):
        return 0
