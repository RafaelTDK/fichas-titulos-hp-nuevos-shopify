#!/usr/bin/env python3
"""
UPLOAD TO SHOPIFY - Subida de productos generados con ChatGPT
Sube títulos, descripciones y metafields de productos HP a Shopify usando GraphQL
"""

import os
import json
import requests
import csv
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from loguru import logger
import sys

# Cargar variables de entorno
load_dotenv()

def clean_env_value(value):
    """Limpia valores del .env eliminando comentarios y espacios"""
    if value:
        # Remover comentarios inline
        value = value.split('#')[0].strip()
        # Remover comillas si existen
        value = value.strip('"').strip("'")
    return value

# Configuración de Shopify
SHOP_NAME = clean_env_value(os.getenv('SHOPIFY_SHOP_NAME'))
ACCESS_TOKEN = clean_env_value(os.getenv('SHOPIFY_ACCESS_TOKEN'))
API_VERSION = clean_env_value(os.getenv('SHOPIFY_API_VERSION', '2023-10'))

if not SHOP_NAME or not ACCESS_TOKEN:
    logger.error("Variables SHOPIFY_SHOP_NAME y SHOPIFY_ACCESS_TOKEN son obligatorias en .env")
    sys.exit(1)

GRAPHQL_URL = f"https://{SHOP_NAME}.myshopify.com/admin/api/{API_VERSION}/graphql.json"
HEADERS = {
    "Content-Type": "application/json",
    "X-Shopify-Access-Token": ACCESS_TOKEN
}

def get_product_by_sku(sku):
    """Busca un producto por SKU usando GraphQL"""
    query = """
    query getProductBySku($query: String!) {
        products(first: 1, query: $query) {
            edges {
                node {
                    id
                    handle
                    title
                    descriptionHtml
                    variants(first: 1) {
                        edges {
                            node {
                                id
                                sku
                            }
                        }
                    }
                    metafields(first: 10) {
                        edges {
                            node {
                                id
                                namespace
                                key
                                value
                            }
                        }
                    }
                }
            }
        }
    }
    """
    
    variables = {"query": f"sku:{sku}"}
    payload = {"query": query, "variables": variables}
    
    try:
        response = requests.post(GRAPHQL_URL, headers=HEADERS, json=payload, timeout=10)
        response.raise_for_status()
        
        data = response.json()
        if 'errors' in data:
            logger.error(f"Error GraphQL: {data['errors']}")
            return None
            
        products = data.get('data', {}).get('products', {}).get('edges', [])
        if products:
            return products[0]['node']
        else:
            logger.warning(f"Producto no encontrado: {sku}")
            return None
            
    except Exception as e:
        logger.error(f"Error buscando producto {sku}: {e}")
        return None

def update_product(product_id, title=None, description_html=None, metafield_value=None):
    """Actualiza un producto con GraphQL"""
    
    # Preparar inputs
    product_input = {"id": product_id}
    if title:
        product_input["title"] = title
    if description_html:
        product_input["descriptionHtml"] = description_html
    
    metafields_input = []
    if metafield_value:
        metafields_input.append({
            "namespace": "custom",
            "key": "impresorascompatiblestonershp", 
            "value": metafield_value,
            "type": "multi_line_text_field"
        })
    
    mutation = """
    mutation productUpdate($input: ProductInput!, $metafields: [MetafieldInput!]) {
        productUpdate(input: $input) {
            product {
                id
                title
                descriptionHtml
            }
            userErrors {
                field
                message
            }
        }
        
        metafieldsSet(metafields: $metafields) {
            metafields {
                id
                namespace
                key
                value
            }
            userErrors {
                field
                message
            }
        }
    }
    """
    
    variables = {
        "input": product_input,
        "metafields": [{"ownerId": product_id, **mf} for mf in metafields_input]
    }
    
    payload = {"query": mutation, "variables": variables}
    
    try:
        response = requests.post(GRAPHQL_URL, headers=HEADERS, json=payload, timeout=15)
        response.raise_for_status()
        
        data = response.json()
        
        if 'errors' in data:
            logger.error(f"Error GraphQL: {data['errors']}")
            return False
            
        # Verificar errores en productUpdate
        product_errors = data.get('data', {}).get('productUpdate', {}).get('userErrors', [])
        if product_errors:
            logger.error(f"Errores en productUpdate: {product_errors}")
            return False
            
        # Verificar errores en metafieldsSet
        metafield_errors = data.get('data', {}).get('metafieldsSet', {}).get('userErrors', [])
        if metafield_errors:
            logger.error(f"Errores en metafieldsSet: {metafield_errors}")
            return False
            
        logger.success(f"Producto actualizado exitosamente: {product_id}")
        return True
        
    except Exception as e:
        logger.error(f"Error actualizando producto {product_id}: {e}")
        return False

def process_csv_file(csv_file, test_mode=True, max_products=None):
    """Procesa archivo CSV y sube productos a Shopify"""
    
    logger.info(f"Procesando archivo: {csv_file}")
    logger.info(f"Modo TEST: {test_mode}")
    
    if not os.path.exists(csv_file):
        logger.error(f"Archivo no encontrado: {csv_file}")
        return
    
    processed = 0
    successful = 0
    errors = 0
    
    try:
        with open(csv_file, 'r', encoding='utf-8', newline='') as f:
            # Detectar si tiene header
            sample = f.read(1024)
            f.seek(0)
            has_header = 'timestamp' in sample.lower() or 'sku' in sample.lower()
            
            reader = csv.reader(f)
            if has_header:
                header = next(reader)
                logger.info(f"Header detectado: {header}")
            
            for row in reader:
                if len(row) < 4:
                    logger.warning(f"Fila incompleta: {row}")
                    continue
                
                timestamp, sku, description_html, status = row[:4]
                
                # Solo procesar exitosos
                if status.lower() != 'true':
                    logger.info(f"Saltando {sku} (status: {status})")
                    continue
                
                processed += 1
                
                if max_products and processed > max_products:
                    logger.info(f"Límite alcanzado: {max_products} productos")
                    break
                
                logger.info(f"Procesando [{processed}]: {sku}")
                
                # Buscar producto en Shopify
                product = get_product_by_sku(sku)
                if not product:
                    logger.error(f"Producto no encontrado en Shopify: {sku}")
                    errors += 1
                    continue
                
                if test_mode:
                    logger.info(f"[TEST MODE] Simulando actualización de {sku}")
                    logger.info(f"[TEST MODE] Product ID: {product['id']}")
                    logger.info(f"[TEST MODE] Título actual: {product['title']}")
                    successful += 1
                else:
                    # Extraer título del HTML
                    # Buscar <h1> o usar SKU como fallback
                    import re
                    title_match = re.search(r'<h1[^>]*>(.*?)</h1>', description_html, re.IGNORECASE | re.DOTALL)
                    new_title = title_match.group(1).strip() if title_match else f"Producto HP {sku}"
                    
                    # Actualizar producto
                    if update_product(
                        product_id=product['id'],
                        title=new_title,
                        description_html=description_html,
                        metafield_value=description_html  # También en metafield
                    ):
                        successful += 1
                        logger.success(f"✅ {sku} actualizado correctamente")
                    else:
                        errors += 1
                        logger.error(f"❌ Error actualizando {sku}")
    
    except Exception as e:
        logger.error(f"Error procesando CSV: {e}")
        return
    
    logger.info(f"Resumen final:")
    logger.info(f"Procesados: {processed}")
    logger.info(f"Exitosos: {successful}")
    logger.info(f"Errores: {errors}")
    logger.info(f"Tasa de éxito: {(successful/processed*100):.1f}%" if processed > 0 else "0%")

def main():
    logger.info("=== UPLOAD TO SHOPIFY ===")
    logger.info("Sube productos generados con ChatGPT a Shopify")
    logger.info("")
    
    # Solicitar archivo CSV
    csv_file = input("Ruta del archivo CSV: ").strip().strip('"')
    if not csv_file:
        logger.error("Ruta CSV requerida")
        return
    
    # Modo de operación
    print("Modos disponibles:")
    print("1. TEST - Solo verificar productos sin actualizar")
    print("2. PRODUCCION - Actualizar productos realmente")
    mode = input("Selecciona modo (1-2): ").strip()
    
    test_mode = mode == "1"
    
    if not test_mode:
        confirm = input("⚠️  MODO PRODUCCION: ¿Estás seguro de actualizar productos en Shopify? (y/N): ").strip().lower()
        if confirm != 'y':
            logger.info("Cancelado")
            return
    
    # Límite de productos
    if test_mode:
        limit_input = input("Límite de productos para test (Enter=3): ").strip()
        max_products = int(limit_input) if limit_input.isdigit() else 3
    else:
        limit_input = input("Límite de productos (Enter=sin límite): ").strip()
        max_products = int(limit_input) if limit_input.isdigit() else None
    
    logger.info(f"Iniciando proceso...")
    logger.info(f"Archivo: {csv_file}")
    logger.info(f"Modo: {'TEST' if test_mode else 'PRODUCCION'}")
    logger.info(f"Límite: {max_products if max_products else 'Sin límite'}")
    
    process_csv_file(csv_file, test_mode, max_products)

if __name__ == "__main__":
    main()
