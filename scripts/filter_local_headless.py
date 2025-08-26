#!/usr/bin/env python3
"""Headless runner para `filter_local_products.py`.
Uso: python scripts/filter_local_headless.py --test-dir <dir> --cond vendor=HP -    # Prepare output dir inside test folder named exactly process_local_<timestamp>
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    out_test = test_products.parent.parent / f"process_local_{ts}"
    out_test.mkdir(parents=True, exist_ok=True)
    # write TEST_TYPE.json
    try:
        md = out_test / 'TEST_TYPE.json'
        md.write_text(json.dumps({'type':'filter_local','conditions':[{'field':f,'values':vals} for (f,vals,_c) in conditions],'source_test_dir':str(test_products),'timestamp':ts}, ensure_ascii=False))
    except Exception:
        passuctType=Consumible
Genera la misma salida que el script interactivo pero sin prompts.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import unicodedata
from typing import Any, Callable, Dict, List, Tuple
from datetime import datetime
import sys
import os
import re
import csv

# Reimplement minimal helpers from filter_local_products.py
def normalize_text(s: str) -> str:
    if s is None:
        return ''
    s = str(s)
    s = unicodedata.normalize('NFKD', s)
    s = ''.join(ch for ch in s if not unicodedata.combining(ch))
    return s.casefold()


def value_matches(target: Any, candidate_values: List[str]) -> bool:
    if target is None:
        return False
    if isinstance(target, list):
        for item in target:
            if value_matches(item, candidate_values):
                return True
        return False
    t = normalize_text(target)
    for cv in candidate_values:
        cvn = normalize_text(cv)
        if cvn in t or t in cvn:
            return True
    return False


def extract_field(product: Dict, field: str):
    parts = field.split('.')
    cur = product
    for p in parts:
        if cur is None:
            return None
        if p == 'variants':
            vs = cur.get('variants') if isinstance(cur, dict) else None
            if not vs:
                return None
            if isinstance(vs, list):
                return [v.get('sku') for v in vs if isinstance(v, dict) and v.get('sku')]
            return None
        if isinstance(cur, dict):
            cur = cur.get(p)
        else:
            return None
    if cur is not None:
        return cur
    target_norm = normalize_text(field)
    def recurse_find(obj):
        results = []
        if isinstance(obj, dict):
            for k, v in obj.items():
                k_norm = normalize_text(k)
                if k_norm == target_norm or target_norm in k_norm or k_norm in target_norm:
                    results.append(v)
                if isinstance(v, (dict, list)):
                    results.extend(recurse_find(v))
        elif isinstance(obj, list):
            for item in obj:
                if isinstance(item, (dict, list)):
                    results.extend(recurse_find(item))
        return results
    found = recurse_find(product)
    if not found:
        return None
    return found


def build_condition(field: str, values: List[str]) -> Callable[[Dict], bool]:
    def cond(product: Dict) -> bool:
        v = extract_field(product, field)
        return value_matches(v, values)
    return cond


def find_json_products(root: Path) -> List[Path]:
    paths = list(root.rglob('**/*_json.json'))
    if not paths:
        paths = list(root.rglob('*.json'))
    return paths


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--test-dir', required=True)
    p.add_argument('--cond', action='append', help='Condition like field=value', default=[])
    args = p.parse_args()
    test_products = Path(args.test_dir)
    if not test_products.exists():
        print(json.dumps({'status':'error','msg':f'Ruta no encontrada: {test_products}'}))
        return
    conditions = []
    funcs = []
    for s in args.cond:
        if '=' in s:
            field, raw = s.split('=',1)
        elif ':' in s:
            field, raw = s.split(':',1)
        elif ' ' in s:
            field, raw = s.split(' ',1)
        else:
            field = s
            raw = ''
        field = field.strip()
        values = [v.strip() for v in raw.split(',') if v.strip()]
        if not values:
            # skip empty
            continue
        conditions.append((field, values, ''))
        funcs.append(build_condition(field, values))

    # Collect products
    json_files = find_json_products(test_products)
    products = []
    for jf in json_files:
        try:
            with open(jf, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if isinstance(data, dict) and data.get('id'):
                    products.append((jf, data))
                elif isinstance(data, list):
                    for it in data:
                        products.append((jf, it))
        except Exception:
            continue
    matched = []
    for (jf, prod) in products:
        keep = True
        for f,vals,comb in conditions:
            cond = build_condition(f, vals)
            if not cond(prod):
                keep = False
                break
        if keep:
            matched.append((jf, prod))
    # Ensure repo root is on sys.path so optional imports work when invoked from anywhere
    try:
        repo_root = Path(__file__).resolve().parent.parent
        sys.path.insert(0, str(repo_root))
    except Exception:
        pass

    # Prepare output dir at SIBLING level to test_products, named process_local_<timestamp>
    ts = datetime.now().strftime('%Y%m%d_%H%M%S')
    out_test = test_products.parent.parent.parent / f"process_local_{ts}"
    out_test.mkdir(parents=True, exist_ok=True)
    # write TEST_TYPE.json
    try:
        md = out_test / 'TEST_TYPE.json'
        md.write_text(json.dumps({'type':'filter_local','conditions':[{'field':f,'values':vals} for (f,vals,_c) in conditions],'source_test_dir':str(test_products),'timestamp':ts}, ensure_ascii=False))
    except Exception:
        pass
    # start logging (best-effort, optional)
    sinks = None
    try:
        from src.utils.logging import start_test_logging, stop_test_logging
        sinks = start_test_logging(str(out_test / 'logs'), ts)
    except Exception:
        sinks = None

    # write filtered_products.json at out_test root (outside 'productos')
    prod_dir = out_test / 'productos'
    prod_dir.mkdir(parents=True, exist_ok=True)
    out_file = out_test / 'filtered_products.json'
    with open(out_file, 'w', encoding='utf-8') as f:
        json.dump([p for (_, p) in matched], f, ensure_ascii=False, indent=2)

    # Simple: write assets (JSON, descripcion, titulo) and a CSV summary without importing src modules
    assets_written = 0
    sample_dirs = []
    csv_path = prod_dir / 'productos_filtrados.csv'
    # ensure CSV header
    header = ['SKU', 'Nombre', 'Fecha', 'Descripcion', 'Metafield_Caracteristicas', 'Metafield_InfoAdicional', 'Archivo_JSON']
    if not csv_path.exists():
        try:
            with open(csv_path, 'w', newline='', encoding='utf-8') as cf:
                writer = csv.writer(cf)
                writer.writerow(header)
        except Exception:
            pass

    for (jf, prod) in matched:
        try:
            variants = prod.get('variants', []) if isinstance(prod, dict) else []
            sku = None
            if variants and isinstance(variants, list):
                sku = variants[0].get('sku') if isinstance(variants[0], dict) else None
            if not sku:
                sku = str(prod.get('id') or 'unk')

            # sanitize sku for folder name: use full SKU sanitized (replace invalid chars)
            safe_sku = re.sub(r"[^A-Za-z0-9._-]", "_", str(sku))

            sku_dir = prod_dir / 'original' / safe_sku
            json_dir = sku_dir / 'JSON'
            desc_dir = sku_dir / 'descripcion'
            title_dir = sku_dir / 'titulo'
            json_dir.mkdir(parents=True, exist_ok=True)
            desc_dir.mkdir(parents=True, exist_ok=True)
            title_dir.mkdir(parents=True, exist_ok=True)

            # write json
            json_path = json_dir / f"{safe_sku}_json.json"
            with open(json_path, 'w', encoding='utf-8') as jfout:
                json.dump(prod, jfout, ensure_ascii=False, indent=2)

            # description
            descripcion = prod.get('descriptionHtml') or prod.get('body_html') or ''
            desc_path = desc_dir / f"{safe_sku}_html.html"
            with open(desc_path, 'w', encoding='utf-8') as df:
                df.write(descripcion)

            # title
            titulo = prod.get('title') or ''
            title_path = title_dir / f"{safe_sku}_titulo.txt"
            with open(title_path, 'w', encoding='utf-8') as tf:
                tf.write(titulo)

            assets_written += 1
            sample_dirs.append(str(sku_dir))

            # write CSV row
            has_car = bool(prod.get('metafield_caracteristicas'))
            has_info = bool(prod.get('metafield_infoadicional'))
            has_desc = bool(descripcion)
            try:
                with open(csv_path, 'a', newline='', encoding='utf-8') as cf:
                    writer = csv.writer(cf)
                    writer.writerow([
                        sku,
                        prod.get('title',''),
                        '',
                        'True' if has_desc else 'False',
                        'True' if has_car else 'False',
                        'True' if has_info else 'False',
                        str(json_path)
                    ])
            except Exception:
                pass
        except Exception as e:
            print(f"Error writing product SKU={sku}: {e}")

    try:
        if sinks:
            # attempt to stop logging if it was started
            try:
                from src.utils.logging import stop_test_logging
                stop_test_logging(sinks)
            except Exception:
                pass
    except Exception:
        pass

    summary = {'status':'ok','total_examined':len(products),'matched':len(matched),'out':str(out_file),'csv':str(csv_path) if 'csv_path' in locals() else '', 'assets_written': assets_written, 'sample_asset_dirs': list(dict.fromkeys(sample_dirs))[:5]}
    print(json.dumps(summary, ensure_ascii=False))

if __name__ == '__main__':
    main()
