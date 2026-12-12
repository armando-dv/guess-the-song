"""Peticiones HTTP sin dependencias (solo se usan en GitHub Actions)."""
import json
import time
import urllib.error
import urllib.parse
import urllib.request

from common import UA


def http_json(url, retries=3):
    for i in range(retries):
        req = urllib.request.Request(url, headers={"User-Agent": UA, "Accept": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.load(r)
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504) and i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            return e.code, None
        except Exception:
            if i < retries - 1:
                time.sleep(3 * (i + 1))
                continue
            return 0, None
    return 0, None


def oembed(yt_id):
    """(código HTTP, canal) de YouTube oEmbed: 200 se puede incrustar, 401/403 no, 404 no existe, 0 fallo de red."""
    code, data = http_json("https://www.youtube.com/oembed?format=json&url="
                           + urllib.parse.quote(f"https://www.youtube.com/watch?v={yt_id}"), retries=2)
    return code, (data or {}).get("author_name", "")


def embed_status(code):
    return {200: "ok", 401: "no_incrustable", 403: "no_incrustable", 404: "no_existe"}.get(code, f"http_{code}")
