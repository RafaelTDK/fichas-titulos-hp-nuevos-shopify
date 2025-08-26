#!/usr/bin/env python3
"""Descargar un producto por SKU y guardar assets en una carpeta de test.

Uso: python scripts/download_by_sku_shopify.py --sku SKU [--test-root test] [--force] [--dry-run]
"""
from pathlib import Path
import sys
import argparse
import json
from datetime import datetime
import os
import time
import importlib

# Asegurar que el paquete src esté en sys.path
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))
sys.path.insert(0, 'src')

m = importlib.import_module('src.utils.logging')
print('import OK ->', getattr(m, 'start_test_logging', 'no-start_test_logging'))

from src.utils.files import save_product_assets
from src.utils.csv import init_csv, append_row
from src.utils.logging import start_test_logging, stop_test_logging
from loguru import logger

# Remove default console sink so loguru messages go only to file sinks added by start_test_logging
logger.remove()


def unique_test_dir(base_root: Path, timestamp: str, force: bool = False) -> Path:
    base = base_root / timestamp
    if force:
        if base.exists():
            # reuse existing
            return base
        return base
    if not base.exists():
        return base
    # append suffix
    i = 1
    while True:
        candidate = base_root / f"{timestamp}_{i}"
        if not candidate.exists():
            return candidate
        i += 1


def main():
    p = argparse.ArgumentParser(description='Descargar producto por SKU')
    p.add_argument('--sku', required=True)
    p.add_argument('--test-root', default='test')
    p.add_argument('--force', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    test_root = Path(args.test_root)
    test_dir = unique_test_dir(test_root, ts, force=args.force)
    products_dir = test_dir / 'productos'

    # crear estructura mínima
    os.makedirs(products_dir, exist_ok=True)

    # metadata del test
    os.makedirs(test_dir, exist_ok=True)
    md = test_dir / 'TEST_TYPE.json'
    md.write_text(json.dumps({'type': 'descargar_por_sku', 'sku': args.sku, 'timestamp': ts}, ensure_ascii=False))

    # iniciar logging (logs dentro de test/<TIMESTAMP>/logs)
    sink_ids = start_test_logging(str(test_dir / 'logs'), ts)

    try:
        if args.dry_run:
            print(f"[dry-run] Creado test dir: {test_dir}")
            print("[dry-run] No se intentará conectar a Shopify.")
            stop_test_logging(sink_ids)
            return

        # Importar funciones de shopify de manera perezosa para poder soportar dry-run sin .env
        try:
            from src.shopify import api as shop_api
            from src.shopify.metafields import fetch_all_metafields
            SHOP_NAME = getattr(shop_api, 'SHOP_NAME', None)
        except Exception as e:
            print(f"No se pudo importar módulos de Shopify: {e}")
            stop_test_logging(sink_ids)
            sys.exit(2)

        sku = args.sku

        # GraphQL attempt: try to fetch product by SKU via GraphQL products query
        GRAPHQL_Q = '''
query productsBySku($first: Int!, $query: String!) {
  products(first: $first, query: $query) {
    edges { node { id title descriptionHtml variants(first:10) { edges { node { id sku price inventoryQuantity selectedOptions { name value } } } } images(first:10) { edges { node { id src altText width height } } } options { name values } metafieldCaracteristicas: metafield(namespace: "custom", key: "caracteristicas") { value } metafieldInfoAdicional: metafield(namespace: "custom", key: "infoadicional") { value } } }
    pageInfo { hasNextPage endCursor }
  }
}
'''

        def save_json_atomic(path: str, data: dict):
            os.makedirs(os.path.dirname(path), exist_ok=True)
            tmp = path + '.tmp'
            with open(tmp, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
            try:
                os.replace(tmp, path)
                return
            except PermissionError:
                try:
                    if os.path.exists(path):
                        os.remove(path)
                    os.replace(tmp, path)
                    return
                except PermissionError:
                    try:
                        with open(path, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        try:
                            if os.path.exists(tmp):
                                os.remove(tmp)
                        except Exception:
                            pass
                        return
                    except Exception:
                        tsf = int(time.time())
                        fallback = f"{path}.{tsf}.json"
                        with open(fallback, 'w', encoding='utf-8') as f:
                            json.dump(data, f, ensure_ascii=False, indent=2)
                        try:
                            if os.path.exists(tmp):
                                os.remove(tmp)
                        except Exception:
                            pass

        def run_graphql(endpoint: str, headers: dict, query: str, variables: dict, timeout: int = 30):
            import requests
            attempts = 0
            while True:
                try:
                    r = requests.post(endpoint, headers=headers, json={'query': query, 'variables': variables}, timeout=timeout)
                except Exception as e:
                    attempts += 1
                    wait = min(2 ** attempts, 30)
                    print(f"Request exception: {e}. Reintentando en {wait}s")
                    time.sleep(wait)
                    if attempts > 5:
                        raise
                    continue

                if r.status_code == 429:
                    ra = r.headers.get('Retry-After')
                    wait = float(ra) if ra is not None else min(2 ** attempts, 60)
                    print(f"Rate limited. Retry after {wait}s")
                    time.sleep(wait)
                    attempts += 1
                    continue

                if r.status_code >= 500:
                    attempts += 1
                    wait = min(2 ** attempts, 30)
                    print(f"Server error {r.status_code}. Reintentando en {wait}s")
                    time.sleep(wait)
                    if attempts > 5:
                        r.raise_for_status()
                    continue

                return r.json()

        # Build endpoint from shop_api if available
        endpoint = None
        headers = None
        try:
            BASE_URL = getattr(shop_api, 'BASE_URL', None)
            HEADERS = getattr(shop_api, 'HEADERS', None)
            if BASE_URL and HEADERS:
                endpoint = BASE_URL.rstrip('/') + '/graphql.json'
                headers = HEADERS
        except Exception:
            endpoint = None

        product = None
        if endpoint and headers:
            query_str = f'variants.sku:{sku}'
            variables = {'first': 1, 'query': query_str}
            resp = run_graphql(endpoint, headers, GRAPHQL_Q, variables)
            if resp and 'data' in resp:
                prod_block = resp['data'].get('products', {})
                edges = prod_block.get('edges', [])
                if edges:
                    node = edges[0].get('node', {})
                    # normalize node similar to collect_1000_graphql
                    node['variants'] = [e.get('node') for e in (node.get('variants', {}).get('edges') or []) if e.get('node')]
                    node['images'] = [e.get('node') for e in (node.get('images', {}).get('edges') or []) if e.get('node')]
                    mcar = node.get('metafieldCaracteristicas')
                    minfo = node.get('metafieldInfoAdicional')
                    node['metafield_caracteristicas'] = (mcar.get('value') if isinstance(mcar, dict) else None) if mcar else None
                    node['metafield_infoadicional'] = (minfo.get('value') if isinstance(minfo, dict) else None) if minfo else None
                    product = node

        # Fallback to REST if GraphQL didn't find product
        if product is None:
            try:
                get_product_by_sku = shop_api.get_product_by_sku
                product = get_product_by_sku(sku)
            except Exception:
                product = None

        if not product:
            print(json.dumps({'status': 'not_found', 'sku': sku}, ensure_ascii=False))
            stop_test_logging(sink_ids)
            return

        # Use metafields obtained from GraphQL (if present); avoid REST per-product
        mets = {}
        if product.get('metafield_caracteristicas') is not None:
            mets['custom.caracteristicas'] = product.get('metafield_caracteristicas')
        if product.get('metafield_infoadicional') is not None:
            mets['custom.infoadicional'] = product.get('metafield_infoadicional')

        # Save product assets as before
        paths = save_product_assets(product, sku, str(products_dir), metafields=mets, shop_name=SHOP_NAME)

        # Defer CSV writing: collect a single row and write CSV at the end
        csv_path = products_dir / 'productos_descargados.csv'
        rows = []
        has_car = bool(mets.get('custom.caracteristicas'))
        has_info = bool(mets.get('custom.infoadicional'))
        has_desc = bool(product.get('body_html'))
        json_path = paths.get('json')
        json_exists = os.path.exists(json_path) if json_path else False
        rows.append([
            sku,
            product.get('title', ''),
            ts,
            'True' if has_desc else 'False',
            'True' if has_car else 'False',
            'True' if has_info else 'False',
            'True' if json_exists else 'False'
        ])

        # write CSV now (single row)
        init_csv(str(csv_path))
        for r in rows:
            append_row(str(csv_path), r)

        resumen = {'status': 'ok', 'sku': sku, 'paths': paths, 'metafields': mets}
        print(json.dumps(resumen, ensure_ascii=False))

    finally:
        stop_test_logging(sink_ids)


if __name__ == '__main__':
    main()
