"""HTTPS для локальной сети: свой центр сертификации и сертификат сервера на адреса этого компьютера.

Браузеры дают «Не гасить экран», установку приложения и офлайн-страницу только по HTTPS.
Публичный сертификат для адреса 192.168… получить нельзя, поэтому сайт создаёт свой центр
сертификации (data/tls/ca.crt). Его один раз устанавливают на телефоны — и сайт открывается
без предупреждений. Нужен пакет cryptography (pip install cryptography).
"""
import datetime
import ipaddress
import json
import os
import socket

CA_DAYS = 3650
SERVER_DAYS = 800          # Apple не доверяет сертификатам сервера дольше 825 дней


def local_addresses():
    """Имена и IP-адреса, по которым к компьютеру заходят из сети."""
    names, ips = {"localhost", socket.gethostname()}, {"127.0.0.1"}
    try:
        ips.update(a for a in socket.gethostbyname_ex(socket.gethostname())[2] if ":" not in a)
    except OSError:
        pass
    try:                                    # основной адрес в сети (без отправки пакетов)
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(("10.255.255.255", 1))
        ips.add(s.getsockname()[0])
        s.close()
    except OSError:
        pass
    extra = os.environ.get("DND_HTTPS_NAMES", "")      # свои имена/адреса через запятую
    for x in filter(None, (v.strip() for v in extra.split(","))):
        try:
            ipaddress.ip_address(x)
            ips.add(x)
        except ValueError:
            names.add(x)
    return sorted(names), sorted(ips)


def ensure(tls_dir, title="Turntables"):
    """Создаёт (или обновляет при смене адресов) сертификаты. Возвращает (server.crt, server.key, ca.crt)."""
    from cryptography import x509
    from cryptography.hazmat.primitives import hashes, serialization
    from cryptography.hazmat.primitives.asymmetric import ec
    from cryptography.x509.oid import ExtendedKeyUsageOID, NameOID

    os.makedirs(tls_dir, exist_ok=True)
    p = {k: os.path.join(tls_dir, k) for k in ("ca.crt", "ca.key", "server.crt", "server.key", "names.json")}
    now = datetime.datetime.now(datetime.timezone.utc)

    def write_key(path, key):
        with open(path, "wb") as f:
            f.write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8,
                                      serialization.NoEncryption()))

    if not (os.path.exists(p["ca.crt"]) and os.path.exists(p["ca.key"])):
        ca_key = ec.generate_private_key(ec.SECP256R1())
        ca_name = x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, f"{title} CA"),
                             x509.NameAttribute(NameOID.ORGANIZATION_NAME, title)])
        ca = (x509.CertificateBuilder().subject_name(ca_name).issuer_name(ca_name)
              .public_key(ca_key.public_key()).serial_number(x509.random_serial_number())
              .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=CA_DAYS))
              .add_extension(x509.BasicConstraints(ca=True, path_length=0), critical=True)
              .add_extension(x509.KeyUsage(digital_signature=True, key_cert_sign=True, crl_sign=True, content_commitment=False,
                                           key_encipherment=False, data_encipherment=False, key_agreement=False,
                                           encipher_only=False, decipher_only=False), critical=True)
              .add_extension(x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()), critical=False)
              .sign(ca_key, hashes.SHA256()))
        write_key(p["ca.key"], ca_key)
        with open(p["ca.crt"], "wb") as f:
            f.write(ca.public_bytes(serialization.Encoding.PEM))
        for k in ("server.crt", "server.key"):
            if os.path.exists(p[k]):
                os.remove(p[k])
    with open(p["ca.key"], "rb") as f:
        ca_key = serialization.load_pem_private_key(f.read(), None)
    with open(p["ca.crt"], "rb") as f:
        ca = x509.load_pem_x509_certificate(f.read())

    names, ips = local_addresses()
    want = {"names": names, "ips": ips}
    try:
        with open(p["names.json"], encoding="utf8") as f:
            have = json.load(f)
        with open(p["server.crt"], "rb") as f:
            old = x509.load_pem_x509_certificate(f.read())
        fresh = have == want and old.not_valid_after_utc - now > datetime.timedelta(days=30)
    except (OSError, ValueError):
        fresh = False
    if not fresh:
        key = ec.generate_private_key(ec.SECP256R1())
        san = [x509.DNSName(n) for n in names] + [x509.IPAddress(ipaddress.ip_address(i)) for i in ips]
        cert = (x509.CertificateBuilder()
                .subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, ips[-1] if ips else "localhost")]))
                .issuer_name(ca.subject).public_key(key.public_key()).serial_number(x509.random_serial_number())
                .not_valid_before(now - datetime.timedelta(days=1)).not_valid_after(now + datetime.timedelta(days=SERVER_DAYS))
                .add_extension(x509.SubjectAlternativeName(san), critical=False)
                .add_extension(x509.BasicConstraints(ca=False, path_length=None), critical=True)
                .add_extension(x509.ExtendedKeyUsage([ExtendedKeyUsageOID.SERVER_AUTH]), critical=False)
                .add_extension(x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_key.public_key()), critical=False)
                .sign(ca_key, hashes.SHA256()))
        write_key(p["server.key"], key)
        with open(p["server.crt"], "wb") as f:
            f.write(cert.public_bytes(serialization.Encoding.PEM))
            f.write(ca.public_bytes(serialization.Encoding.PEM))      # цепочка: сервер + центр
        with open(p["names.json"], "w", encoding="utf8") as f:
            json.dump(want, f)
    return p["server.crt"], p["server.key"], p["ca.crt"]
