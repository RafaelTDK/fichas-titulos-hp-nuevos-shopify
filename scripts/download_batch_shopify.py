#!/usr/bin/env python3
"""Descargar un lote de productos por start/count y guardar assets/lotes en carpeta de test.

Uso: python scripts/download_batch_shopify.py --start 0 --count 100 [--test-root test] [--force] [--dry-run]
"""
from pathlib import Path
import sys
import argparse
import json
from datetime import datetime
import os
import time

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

from src.utils.files import save_product_assets, write_lote
from src.utils.csv import init_csv, append_row
from src.utils.logging import start_test_logging, stop_test_logging
from loguru import logger

# Remove default console sink so loguru messages go only to file sinks added by start_test_logging
logger.remove()


def unique_test_dir(base_root: Path, timestamp: str, force: bool = False) -> Path:
    base = base_root / timestamp
    if force:
        if base.exists():
            return base
        return base
    if not base.exists():
        return base
    i = 1
    while True:
        candidate = base_root / f"{timestamp}_{i}"
        if not candidate.exists():
            return candidate
        i += 1


def main():
    p = argparse.ArgumentParser(description='Descargar un batch de productos')
    p.add_argument('--start', type=int, default=0)
    p.add_argument('--count', type=int, default=100)
    p.add_argument('--test-root', default='test')
    p.add_argument('--force', action='store_true')
    p.add_argument('--dry-run', action='store_true')
    args = p.parse_args()

    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    test_root = Path(args.test_root)
    test_dir = unique_test_dir(test_root, ts, force=args.force)
    products_dir = test_dir / 'productos'
    os.makedirs(products_dir, exist_ok=True)

    md = test_dir / 'TEST_TYPE.json'
    md.write_text(json.dumps({'type': 'descargar_cantidad', 'start': args.start, 'count': args.count, 'timestamp': ts}, ensure_ascii=False))

    # iniciar logging (logs dentro de test/<TIMESTAMP>/logs)
    sink_ids = start_test_logging(str(test_dir / 'logs'), ts)

    try:
        if args.dry_run:
            print(f"[dry-run] Creado test dir: {test_dir}")
            print("[dry-run] No se intentará conectar a Shopify.")
            stop_test_logging(sink_ids)
            return

        try:
            from src.shopify import api as shop_api
            SHOP_NAME = getattr(shop_api, 'SHOP_NAME', None)
        except Exception as e:
            print(f"No se pudo importar módulos de Shopify: {e}")
            stop_test_logging(sink_ids)
            sys.exit(2)

        # GraphQL-only batch retrieval (no REST fallback)
        BASE_URL = getattr(shop_api, 'BASE_URL', None)
        HEADERS = getattr(shop_api, 'HEADERS', None)
        if not (BASE_URL and HEADERS):
            print("GraphQL endpoint or headers not configured; aborting (GraphQL-only mode).")
            stop_test_logging(sink_ids)
            sys.exit(2)

        endpoint = BASE_URL.rstrip('/') + '/graphql.json'
        GRAPHQL_Q = '''
query productsQuery($first: Int!, $after: String) {
        products(first: $first, after: $after) {
            edges { node { id title descriptionHtml vendor productType createdAt handle updatedAt publishedAt tags status variants(first:10) { edges { node { id sku price inventoryQuantity selectedOptions { name value } } } } images(first:10) { edges { node { id src altText width height } } } options { name values } metafieldCaracteristicas: metafield(namespace: "custom", key: "caracteristicas") { value } metafieldInfoAdicional: metafield(namespace: "custom", key: "infoadicional") { value } } }
            pageInfo { hasNextPage endCursor }
        }
}
'''
        def run_graphql(endpoint, headers, query, variables):
            import requests
            attempts = 0
            while True:
                try:
                    r = requests.post(endpoint, headers=headers, json={'query': query, 'variables': variables}, timeout=30)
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

        try:
            # For batch script we'll request count products starting from 0 using GraphQL pages
            to_get = args.count
            per_page = 100 if to_get > 100 else to_get
            after = None
            collected_list = []
            while len(collected_list) < to_get:
                need = min(per_page, to_get - len(collected_list))
                variables = {'first': need, 'after': after}
                resp = run_graphql(endpoint, HEADERS, GRAPHQL_Q, variables)
                if not resp or 'data' not in resp:
                    break
                block = resp['data'].get('products') or {}
                edges = block.get('edges', [])
                for e in edges:
                    node = e.get('node') or {}
                    # normalize node
                    node['variants'] = [v.get('node') for v in (node.get('variants', {}).get('edges') or []) if v.get('node')]
                    node['images'] = [i.get('node') for i in (node.get('images', {}).get('edges') or []) if i.get('node')]
                    mcar = node.get('metafieldCaracteristicas')
                    minfo = node.get('metafieldInfoAdicional')
                    node['metafield_caracteristicas'] = (mcar.get('value') if isinstance(mcar, dict) else None) if mcar else None
                    node['metafield_infoadicional'] = (minfo.get('value') if isinstance(minfo, dict) else None) if minfo else None
                    collected_list.append(node)
                pageInfo = block.get('pageInfo', {})
                if not pageInfo.get('hasNextPage'):
                    break
                after = pageInfo.get('endCursor')
            products = collected_list
        except Exception as e:
            print(f"GraphQL retrieval failed: {e}")
            stop_test_logging(sink_ids)
            sys.exit(2)

        if not products:
            print("No products retrieved via GraphQL; aborting.")
            stop_test_logging(sink_ids)
            sys.exit(2)

        csv_path = products_dir / 'productos_descargados.csv'
        # Defer CSV writing until we've saved per-product files: collect rows in memory
        rows = []

        lote_idx = 1
        saved_products = []
        total = 0
        for product in products:
            # elegir SKU: primera variante si existe
            variants = product.get('variants', [])
            sku = None
            if variants and isinstance(variants, list):
                first_var = variants[0] if len(variants) > 0 else None
                sku = first_var.get('sku') if isinstance(first_var, dict) else None
            if not sku:
                sku = str(product.get('id') or '')
            # Use metafields extracted by GraphQL query; avoid REST per-product
            mets = {}
            if product.get('metafield_caracteristicas') is not None:
                mets['custom.caracteristicas'] = product.get('metafield_caracteristicas')
            if product.get('metafield_infoadicional') is not None:
                mets['custom.infoadicional'] = product.get('metafield_infoadicional')
            # Save per-product JSON using same pattern as collect_1000_graphql
            # determine a key: sku preferred
            try:
                vlist = product.get('variants', [])
                first_sku = vlist[0].get('sku') if vlist and isinstance(vlist, list) and isinstance(vlist[0], dict) else ''
            except Exception:
                first_sku = ''
            key = first_sku or product.get('id') or f'prod_{total+1}'
            out_product = os.path.join(str(products_dir), f"{key}.json")
            try:
                # reuse save_product_assets to also write JSON/description/title files
                paths = save_product_assets(product, key, str(products_dir), metafields=mets, shop_name=SHOP_NAME)
            except Exception:
                paths = {}

            # prepare CSV row but defer writing
            has_car = bool(mets.get('custom.caracteristicas'))
            has_info = bool(mets.get('custom.infoadicional'))
            has_desc = bool(product.get('body_html'))
            json_path = paths.get('json')
            json_exists = os.path.exists(json_path) if json_path else False
            rows.append([
                key,
                product.get('title', ''),
                ts,
                'True' if has_desc else 'False',
                'True' if has_car else 'False',
                'True' if has_info else 'False',
                'True' if json_exists else 'False'
            ])
            saved_products.append(product)
            total += 1
            # Progreso sencillo: imprimir cada 10 productos
            if total % 10 == 0:
                lote_num = (total - 1) // 1000 + 1  # Lote actual basado en grupos de 1000
                logger.info(f"Lote {lote_num} - Producto {total}")
            # Do NOT write lotes here; defer until after all products are processed

        # After processing all products, write lotes in chunks of 1000
        lotes_written = 0
        if saved_products:
            for i in range(0, len(saved_products), 1000):
                chunk = saved_products[i:i+1000]
                write_lote(chunk, base_dir=os.path.join('data', 'productos'), test_dir=str(test_dir), lote_index=lote_idx)
                lote_idx += 1
                lotes_written += 1

        # Now write CSV rows (deferred)
        init_csv(str(csv_path))
        for r in rows:
            append_row(str(csv_path), r)

        print(json.dumps({'status': 'ok', 'total': total, 'lotes_written': lotes_written}, ensure_ascii=False))

    finally:
        stop_test_logging(sink_ids)


if __name__ == '__main__':
    main()
