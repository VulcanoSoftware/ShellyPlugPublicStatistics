"""Reads the power meter of the plug over the local network."""
import hashlib
import http.client
import json
import re
import secrets

PATH = "/rpc/PM1.GetStatus?id=0"


class PlugError(Exception):
    pass


def read_plug(host, password):
    status, challenge, body = _get(host)
    if status == 401:
        if not password:
            raise PlugError("the plug asks for a password; set plug.password in config.yml")
        status, _, body = _get(host, _digest(challenge, password))
        if status == 401:
            raise PlugError("the plug refused the password")
    if status == 404:
        raise PlugError("this device has no PM1 power meter; is it a Shelly Plug PM Gen3?")
    if status != 200:
        raise PlugError(f"the plug answered with HTTP {status}")
    try:
        reading = json.loads(body)
    except ValueError as e:
        raise PlugError("unexpected answer from the plug") from e
    if not isinstance(reading, dict):
        raise PlugError("unexpected answer from the plug")
    return reading


def _get(host, authorization=None):
    connection = http.client.HTTPConnection(host, timeout=5)
    try:
        headers = {"Authorization": authorization} if authorization else {}
        connection.request("GET", PATH, headers=headers)
        r = connection.getresponse()
        return r.status, r.getheader("WWW-Authenticate", ""), r.read(65536)
    except (OSError, http.client.HTTPException) as e:
        raise PlugError(f"no connection to {host}: {e}") from e
    finally:
        connection.close()


def _digest(challenge, password):
    """Answers the SHA-256 challenge that Gen2+ devices use (RFC 7616)."""
    realm = re.search(r'realm="([^"]*)"', challenge)
    nonce = re.search(r'\bnonce="?([^",\s]+)', challenge)
    if not realm or not nonce:
        raise PlugError("the plug sent an unknown login challenge")
    realm, nonce, cnonce = realm[1], nonce[1], secrets.token_hex(16)

    def sha(text):
        return hashlib.sha256(text.encode()).hexdigest()

    response = sha(":".join((sha(f"admin:{realm}:{password}"), nonce, "00000001", cnonce,
                             "auth", sha(f"GET:{PATH}"))))
    return (f'Digest username="admin", realm="{realm}", nonce="{nonce}", uri="{PATH}", '
            f'algorithm=SHA-256, qop=auth, nc=00000001, cnonce="{cnonce}", response="{response}"')
