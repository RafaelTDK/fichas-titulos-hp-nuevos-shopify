# files.py - Funciones para manejo de archivos
import os
import json
import re


def save_product_json(product, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w', encoding='utf-8') as f:
        json.dump(product, f, ensure_ascii=False, indent=2)


def save_product_assets(product, sku, base_dir, metafields=None, shop_name=None):
    """
    Guarda la estructura por SKU:
    base_dir/original/<SKU>/original/JSON/<SKU>_json.json
    base_dir/original/<SKU>/original/descripcion/<SKU>_html.html
    base_dir/original/<SKU>/original/titulo/<SKU>_titulo.txt

    `product` es el objeto completo tal como viene de Shopify.
    `metafields` es un dict opcional que se adjunta al JSON guardado.
    """
    # Ensure sku is a string; fallback to product id if missing
    if not sku:
        sku = str(product.get('id') or '')

    # Sanitize sku to produce a safe directory name on Windows.
    # Use the SKU value (full) but replace characters not allowed in filenames with '_'.
    safe_sku = re.sub(r"[^A-Za-z0-9._-]", "_", str(sku)) if sku is not None else ''

    sku_dir = os.path.join(base_dir, 'original', safe_sku, 'original')
    json_dir = os.path.join(sku_dir, 'JSON')
    desc_dir = os.path.join(sku_dir, 'descripcion')
    title_dir = os.path.join(sku_dir, 'titulo')

    os.makedirs(json_dir, exist_ok=True)
    os.makedirs(desc_dir, exist_ok=True)
    os.makedirs(title_dir, exist_ok=True)

    # JSON
    product_copy = dict(product)
    if metafields is not None:
        product_copy.setdefault('metafields', metafields)
    # Añadir información de origen al JSON para identificar que viene de Shopify
    if shop_name:
        product_copy.setdefault('source', {})
        product_copy['source']['shop'] = shop_name
    json_path = os.path.join(json_dir, f"{safe_sku}_json.json")
    with open(json_path, 'w', encoding='utf-8') as f:
        json.dump(product_copy, f, ensure_ascii=False, indent=2)

    # Descripción: prefer GraphQL 'descriptionHtml' if present, fallback to REST 'body_html'
    descripcion = product.get('descriptionHtml') or product.get('body_html') or ''
    desc_path = os.path.join(desc_dir, f"{safe_sku}_html.html")
    with open(desc_path, 'w', encoding='utf-8') as f:
        f.write(descripcion)

    # Título: write the product title only (no shop prefix). shop_name remains in JSON metadata.
    titulo = product.get('title') or ''
    title_path = os.path.join(title_dir, f"{safe_sku}_titulo.txt")
    with open(title_path, 'w', encoding='utf-8') as f:
        f.write(titulo)

    return {
        'json': json_path,
        'descripcion': desc_path,
        'titulo': title_path
    }


def write_lote(batch, base_dir, test_dir=None, lote_index=1):
    """
    Escribe un lote (lista de dicts) en base_dir/lotes/products_{lote_index:03d}.json
    y opcionalmente copia la misma salida en test_dir/productos/lotes/.
    Devuelve la ruta escrita.
    """
    lotes_dir = os.path.join(base_dir, 'lotes')
    os.makedirs(lotes_dir, exist_ok=True)
    lote_file = os.path.join(lotes_dir, f'products_{lote_index:03d}.json')
    with open(lote_file, 'w', encoding='utf-8') as f:
        json.dump(batch, f, ensure_ascii=False, indent=2)

    if test_dir:
        test_lotes_dir = os.path.join(test_dir, 'productos', 'lotes')
        os.makedirs(test_lotes_dir, exist_ok=True)
        test_lote_file = os.path.join(test_lotes_dir, f'products_{lote_index:03d}.json')
        with open(test_lote_file, 'w', encoding='utf-8') as f:
            json.dump(batch, f, ensure_ascii=False, indent=2)

    return lote_file
