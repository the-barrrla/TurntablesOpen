"""Push «Ваш ход!»: шифрование по RFC 8291, подписка, сообщение владельцу героя при смене хода — и только если он не смотрит на сайт."""
import json
import struct
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from common import *
import seed  # noqa: F401  (Мастер gm, игроки pl и pl2 с героями Торин и Элара)
from turntables import webpush as W

# --- контрольный пример RFC 8291 (приложение A) ---
eph = ec.derive_private_key(int.from_bytes(W.unb64u("yfWPiYE-n46HLnH0KqZOF1fJJU3MYrct3AELtAQ-oRw"), "big"), ec.SECP256R1())
body = W.encrypt(b"When I grow up, I want to be a watermelon",
                 "BCVxsr7N_eNgVRqvHtD0zTZsEc6-VV-JvLexhqUzORcxaOzi6-AYWXvTBHm4bjyPjs7Vd8pZGH6SRpkNtoIAiw4", "BTBZMqHH6r4Tts7J_aSIgg",
                 _ephemeral=eph, _salt=W.unb64u("DGv6ra1nlYgDCS1FRnbzlw"))
ok(W.b64u(body) == "DGv6ra1nlYgDCS1FRnbzlwAAEABBBP4z9KsN6nGRTbVYI_c7VJSPQTBtkgcy27mlmlMoZIIgDll6e3vCYLocInmYWAmS6TlzAC8wEqKK6PBru3jl7A_yl95bQ"
                   "pu6cVPTpK4Mqgkf1CXztLVBSt2Ks3oZwbuwXPXLWyouBWLVWGNWQexSgSxsj_Qulcy4a-fN", "шифрование совпадает с примером RFC 8291")

# --- «браузер» игрока: свои ключи, расшифровка как в браузере ---
ua = ec.generate_private_key(ec.SECP256R1())
ua_pub = ua.public_key().public_bytes(serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
auth = b"0123456789abcdef"


def decrypt(data):
    salt, idlen = data[:16], data[20]
    as_pub = data[21:21 + idlen]
    shared = ua.exchange(ec.ECDH(), ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), as_pub))
    ikm = W._hmac(W._hmac(auth, shared), b"WebPush: info\x00" + ua_pub + as_pub + b"\x01")
    prk = W._hmac(salt, ikm)
    plain = AESGCM(W._hmac(prk, b"Content-Encoding: aes128gcm\x00\x01")[:16]).decrypt(W._hmac(prk, b"Content-Encoding: nonce\x00\x01")[:12], data[21 + idlen:], None)
    return json.loads(plain.rstrip(b"\x00")[:-1])


got = []


class Push(BaseHTTPRequestHandler):
    def do_POST(self):
        got.append((dict(self.headers), self.rfile.read(int(self.headers["Content-Length"]))))
        self.send_response(201); self.end_headers()

    def log_message(self, *a):
        pass


srv = HTTPServer(("127.0.0.1", 0), Push)
threading.Thread(target=srv.serve_forever, daemon=True).start()
endpoint = f"http://127.0.0.1:{srv.server_port}/push/abc"

gm, pl = client("gm", admin=True, create=False), client("pl", create=False)
cid = q("SELECT id FROM campaigns WHERE status='current'")[0]["id"]
torin = q("SELECT id FROM characters WHERE name='Торин'")[0]["id"]
elara = q("SELECT id FROM characters WHERE name='Элара'")[0]["id"]
ok(len(W.unb64u(pl.get("/push/key").get_json()["key"])) == 65, "открытый ключ сервера — 65 байт")
sub = {"endpoint": "https://push.example/abc", "keys": {"p256dh": W.b64u(ua_pub), "auth": W.b64u(auth)}}
ok(pl.post("/push/subscribe", data={"csrf_token": pl.t, "sub": json.dumps(sub)}).get_json()["ok"], "игрок подписал устройство")
ok(pl.post("/push/subscribe", data={"csrf_token": pl.t, "sub": json.dumps(sub)}).status_code == 200 and len(q("SELECT * FROM push_subs")) == 1,
   "повторная подписка того же устройства не дублируется")
ok(pl.post("/push/subscribe", data={"csrf_token": pl.t, "sub": json.dumps({"endpoint": "http://evil"})}).status_code == 400, "битая подписка отклонена")
x("UPDATE push_subs SET endpoint = ?", (endpoint,))      # тестовый «push-сервис» — локальный


def wait(n):
    t = time.time()
    while len(got) < n and time.time() - t < 5:
        time.sleep(.05)
    time.sleep(.2)


owner = {torin: q("SELECT owner_id FROM characters WHERE id = ?", (torin,))[0]["owner_id"],
         elara: q("SELECT owner_id FROM characters WHERE id = ?", (elara,))[0]["owner_id"]}
pl_id = q("SELECT id FROM users WHERE username='pl'")[0]["id"]
mine = torin if owner[torin] == pl_id else elara
other = elara if mine == torin else torin
gm.post(f"/campaign/{cid}/session/live", data={"csrf_token": gm.t, "action": "start", "number": "1"})
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": false}', cid))   # сначала ход по одному
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "start", "pc": [torin, elara]})
rows = {r["name"]: r["id"] for r in q("SELECT id, name FROM combatants")}
mine_name = q("SELECT name FROM characters WHERE id = ?", (mine,))[0]["name"]
other_name = q("SELECT name FROM characters WHERE id = ?", (other,))[0]["name"]
A.PUSH_SEEN.clear()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{rows[other_name]}": "18", f"ini_{rows[mine_name]}": "5"})
wait(1)
ok(not got, "ход чужого героя — игроку ничего не приходит")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
wait(1)
ok(len(got) == 1, "ход героя игрока — пришло одно сообщение")
h, data = got[0]
msg = decrypt(data)
ok(msg["title"] == "Ваш ход!" and mine_name in msg["body"] and msg["url"].endswith("#combat"), "в сообщении — «Ваш ход!», имя героя и ссылка на бой")
ok(h["Content-Encoding"] == "aes128gcm" and h["Authorization"].startswith("vapid t=") and h.get("Topic") == f"turn{cid}",
   "заголовки: aes128gcm, подпись VAPID, тема хода")
# подпись VAPID проверяется открытым ключом сервера
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature
jwt = h["Authorization"].split("t=")[1].split(",")[0]
head_body, sig = jwt.rsplit(".", 1)
raw = W.unb64u(sig)
srv_pub = ec.EllipticCurvePublicKey.from_encoded_point(ec.SECP256R1(), W.unb64u(pl.get("/push/key").get_json()["key"]))
srv_pub.verify(encode_dss_signature(int.from_bytes(raw[:32], "big"), int.from_bytes(raw[32:], "big")), head_body.encode(), ec.ECDSA(hashes.SHA256()))
ok(json.loads(W.unb64u(head_body.split(".")[1]))["aud"] == f"http://127.0.0.1:{srv.server_port}", "подпись VAPID верна, адресат — push-служба")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "save", f"ini_{rows[other_name]}": "18", f"ini_{rows[mine_name]}": "5"})
ok(q("SELECT live_version FROM campaigns WHERE id = ?", (cid,))[0]["live_version"] > 0, "бой изменился")
wait(2)
ok(len(got) == 1, "другие изменения в тот же ход повторно не присылают")

# игрок смотрит на сайт (вкладка видна и опрашивает) — сайт сам покажет «Ваш ход!»
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
pl.get("/live")
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})
wait(2)
ok(len(got) == 1, "когда игрок на сайте, push не нужен")

# общий ход героев: герои подряд по инициативе ходят вместе — «Ваш ход!» и второму в группе
x("UPDATE campaigns SET combat_rules = ? WHERE id = ?", ('{"group_turns": true}', cid))
A.PUSH_SEEN.clear()
gm.post(f"/campaign/{cid}/combat", data={"csrf_token": gm.t, "action": "next"})          # новый раунд: ходят оба героя
wait(2)
ok(len(got) == 2 and mine_name in decrypt(got[1][1])["body"], "общий ход: «Ваш ход!» пришёл и игроку второго героя группы")

ok(pl.post("/push/test", data={"csrf_token": pl.t}).get_json()["devices"] == 1, "пробное уведомление уходит на подписанное устройство")
wait(2)
ok(len(got) == 3 and decrypt(got[2][1])["tag"] == "turn-test", "пробное сообщение дошло")
pl.post("/push/unsubscribe", data={"csrf_token": pl.t, "endpoint": endpoint})
ok(not q("SELECT * FROM push_subs"), "отписка удаляет устройство")
srv.shutdown()
print("ALL OK")
