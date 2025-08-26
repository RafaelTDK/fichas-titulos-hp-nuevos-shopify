# api.py - Funciones para interactuar con la API de Shopify
import os
import requests
import time
import random
from dotenv import load_dotenv
from loguru import logger

load_dotenv()
SHOP_NAME    = os.getenv('SHOPIFY_SHOP_NAME')
ACCESS_TOKEN = os.getenv('SHOPIFY_ACCESS_TOKEN')
API_VERSION  = os.getenv('SHOPIFY_API_VERSION')
if not SHOP_NAME:
    raise ValueError("La variable SHOPIFY_SHOP_NAME es obligatoria en el archivo .env")
if not ACCESS_TOKEN:
    raise ValueError("La variable SHOPIFY_ACCESS_TOKEN es obligatoria en el archivo .env")
if not API_VERSION:
    raise ValueError("La variable SHOPIFY_API_VERSION es obligatoria en el archivo .env")
BASE_URL     = f"https://{SHOP_NAME}.myshopify.com/admin/api/{API_VERSION}"
HEADERS = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

DEFAULT_TIMEOUT = 15


def get_all_products(params=None, timeout=DEFAULT_TIMEOUT, max_pages=500):
    """
    Descarga todos los productos de la tienda Shopify con reintentos y tope de páginas.
    params: diccionario de parámetros para filtrar (opcional)
    timeout: timeout por petición
    max_pages: evita bucles infinitos en paginación
    """
    url = f"{BASE_URL}/products.json?limit=250"
    productos = []
    next_url = url
    page = 1
    while next_url and page <= max_pages:
        logger.info(f"🔄 Página {page}: Solicitando {next_url}")
        attempts = 0
        while attempts < 3:
            try:
                logger.debug(f"📡 HTTP GET: {next_url}")
                response = requests.get(next_url, headers=HEADERS, params=(params if next_url.endswith('/products.json?limit=250') else None), timeout=timeout)
                logger.info(f"✅ HTTP {response.status_code}: Recibidos {len(response.json().get('products', []))} productos")
                response.raise_for_status()
                break
            except requests.RequestException as e:
                attempts += 1
                backoff = min(2 ** attempts, 60)
                logger.warning(f"❌ Error HTTP (intento {attempts}/3): {e}")
                logger.warning(f"⏳ Reintentando en {backoff}s...")
                time.sleep(backoff)
        else:
            logger.error(f"💥 FALLO: No se pudo obtener página {page} tras 3 intentos")
            break

        batch = response.json().get('products', [])
        productos.extend(batch)
        link_header = response.headers.get("Link", "")
        next_url = None
        if link_header:
            # parse_header_links puede fallar si el header viene en formato inesperado
            try:
                links = requests.utils.parse_header_links(link_header.rstrip('>').replace('>,', '>, '))
                for link in links:
                    if link.get("rel") == "next":
                        next_url = link.get("url")
                        break
            except Exception as e:
                logger.debug(f"No se pudo parsear Link header: {e}")
        page += 1
        time.sleep(0.5 + random.random() * 0.2)

    if page > max_pages:
        logger.warning(f"Se alcanzó el límite max_pages={max_pages}; se han descargado {len(productos)} productos hasta ahora")

    return productos


def get_product_by_sku(sku):
    productos = get_all_products()
    for product in productos:
        for variant in product.get('variants', []):
            if variant.get('sku') == sku:
                return product
    return None


def get_products_batch(start=0, count=100):
    """Trae una cantidad limitada de productos de forma robusta.
    Nota: para simplicidad se obtienen páginas y se hace slicing; no implementa cursor-based paging aquí.
    """
    # Intentar pedir una sola página grande si count <= 250
    if count <= 250:
        url = f"{BASE_URL}/products.json?limit={count}"
        try:
            r = requests.get(url, headers=HEADERS, timeout=DEFAULT_TIMEOUT)
            r.raise_for_status()
            return r.json().get('products', [])
        except Exception as e:
            logger.warning(f"Fallo al obtener batch directo limit={count}: {e}. Cayendo a get_all_products()")
    productos = get_all_products()
    return productos[start:start+count]


def check_connection(timeout=15):
    """Comprueba conexión sencilla a la API usando las credenciales cargadas en este módulo.
    Devuelve True si la respuesta es 200, False en otro caso.
    """
    url = f"{BASE_URL}/products.json?limit=1"
    try:
        r = requests.get(url, headers=HEADERS, timeout=timeout)
        if r.status_code == 200:
            logger.info('Conexión a la API OK (200)')
            return True
        logger.error(f'Error en conexión: status={r.status_code} body={r.text[:200]}')
        return False
    except Exception as e:
        logger.exception(f'Excepción al conectar: {e}')
        return False
