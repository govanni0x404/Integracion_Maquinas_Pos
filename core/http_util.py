"""
Cliente HTTP mínimo (urllib) compartido por las integraciones en la nube
(Mercado Pago y TUU): no agrega dependencias al .exe.
"""
import json
import http.client
import ssl
import urllib.request
import urllib.error
from functools import lru_cache


@lru_cache(maxsize=1)
def contexto_ssl():
    """
    Contexto HTTPS que confía en las raíces de Windows Y en la lista de Mozilla
    (paquete certifi, va dentro del .exe). Windows baja algunas raíces recién
    cuando las necesita (ej. ISRG Root X1 de Let's Encrypt, la de datamaule.cl):
    en una caja que nunca la usó, Python fallaba con CERTIFICATE_VERIFY_FAILED.
    La verificación del certificado sigue siempre activa.
    """
    ctx = ssl.create_default_context()
    try:
        import certifi
        ctx.load_verify_locations(cafile=certifi.where())
    except Exception:
        pass  # sin certifi se usan solo las raíces del sistema
    return ctx


def es_error_certificado(e):
    """True si la excepción (o su causa) es un certificado HTTPS no confiable."""
    razon = getattr(e, "reason", e)
    return isinstance(razon, ssl.SSLCertVerificationError) or "CERTIFICATE_VERIFY_FAILED" in str(e)


def http_json(method: str, url: str, headers: dict | None = None, payload: dict | None = None, timeout: int = 15):
    data = None
    req_headers = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        req_headers.setdefault("Content-Type", "application/json")

    req = urllib.request.Request(url, data=data, method=method.upper(), headers=req_headers)
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=contexto_ssl()) as resp:
            status = resp.getcode()
            body = resp.read()
    except urllib.error.HTTPError as e:
        status = int(getattr(e, "code", 0) or 0)
        try:
            body = e.read()
        except Exception:
            body = b""
    decoded = body.decode("utf-8", errors="replace") if body else ""
    try:
        parsed = json.loads(decoded) if decoded else {}
    except Exception:
        parsed = {"raw": decoded}
    return status, parsed


def error_de_red_ambiguo(e):
    """True si, pese al error, el pedido pudo haber llegado al servidor remoto
    (timeout o conexión cortada después de enviarlo). Un DNS caído o una
    conexión rechazada, en cambio, garantizan que no salió nada."""
    reason = getattr(e, "reason", e)
    return isinstance(reason, (TimeoutError, ConnectionResetError, http.client.HTTPException))
