# metafields.py - Funciones para manejar metafields de productos Shopify
import time
import requests
from .api import BASE_URL, HEADERS
from loguru import logger


def fetch_all_metafields(product_id, timeout=15):
    """
    Obtiene únicamente los metafields que nos interesan (custom.caracteristicas,
    custom.infoadicional) para un producto y devuelve un diccionario con esas
    claves si existen.
    Maneja 429 con Retry-After.
    """
    wanted = {"custom.caracteristicas", "custom.infoadicional"}
    url = f"{BASE_URL}/products/{product_id}/metafields.json"
    backoff = 1.0
    attempts = 0
    while True:
        try:
            resp = requests.get(url, headers=HEADERS, timeout=timeout)
        except requests.RequestException as e:
            attempts += 1
            if attempts >= 3:
                logger.warning(f"Error al obtener metafields para {product_id}: {e}")
                return {}
            time.sleep(min(2 ** attempts, 10))
            continue

        if resp.status_code == 429:
            ra_header = resp.headers.get("Retry-After")
            retry_after = float(ra_header) if ra_header is not None else backoff
            logger.warning(f"Rate limit al obtener metafields para {product_id}. Reintentando en {retry_after}s")
            time.sleep(retry_after)
            backoff = min(backoff * 2, 60.0)
            continue

        try:
            resp.raise_for_status()
        except Exception as e:
            logger.warning(f"Error HTTP al obtener metafields para {product_id}: {e}")
            return {}

        mets = resp.json().get("metafields", [])
        out = {}
        for m in mets:
            ns = m.get('namespace')
            key = m.get('key')
            full = f"{ns}.{key}" if ns and key else None
            if full in wanted:
                out[full] = m.get('value')
        return out
