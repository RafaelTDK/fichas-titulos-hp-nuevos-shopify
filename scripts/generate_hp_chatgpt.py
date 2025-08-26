#!/usr/bin/env python3
"""
GENERADOR PROFESIONAL HP CON CHATGPT - VERSION CORREGIDA
Genera contenido profesional para productos HP usando ChatGPT con prompts optimizados.
"""

import json
import os
from pathlib import Path
from datetime import datetime
from dotenv import load_dotenv
from loguru import logger
import pandas as pd
import re

# Cargar variables de entorno
load_dotenv()

# Agregar el directorio raíz al path para imports
import sys
from pathlib import Path
script_dir = Path(__file__).parent
root_dir = script_dir.parent
sys.path.insert(0, str(root_dir))

# Importar módulos locales
from src.utils.csv import init_csv, append_row
from src.utils.files import save_product_assets
from src.utils.logging import start_test_logging, stop_test_logging

# Importar OpenAI
from openai import OpenAI
client = OpenAI(api_key=os.getenv('OPENAI_API_KEY'))

def extract_hp_product_info(product_data):
    """Extrae información específica de productos HP con logging mejorado"""
    try:
        logger.info("=== EXTRAYENDO INFORMACIÓN HP ===")
        
        # 1. Obtener datos básicos
        sku = product_data.get('sku', 'Unknown')
        if not sku or sku == 'Unknown':
            variants = product_data.get('variants', [])
            if variants and len(variants) > 0:
                sku = variants[0].get('sku', 'Unknown')
        
        title = product_data.get('title', '')
        tags = product_data.get('tags', [])
        description_html = product_data.get('descriptionHtml', '')
        
        logger.info(f"SKU: {sku}")
        logger.info(f"Título: {title}")
        
        # 2. Preparar texto para búsqueda
        if isinstance(tags, list):
            tags_str = ' '.join(tags)
        else:
            tags_str = str(tags)
        
        combined = f"{title} {tags_str} {description_html}".lower()
        
        # 3. BUSCAR SERIE HP
        hp_series_patterns = [
            (r'tinta\s*hp\s*(\d+[a-z]*)', 'Tinta HP XX'),
            (r'hp\s*(\d+[a-z]*)', 'HP XX'),
            (r'cartucho\s*hp\s*(\d+[a-z]*)', 'Cartucho HP XX'),
            (r'(\d+[a-z]*)\s*(?:tinta|ink|cartucho)', 'XX Tinta/Ink/Cartucho'),
        ]
        
        serie_match = None
        for pattern, description in hp_series_patterns:
            match = re.search(pattern, combined)
            if match:
                serie_match = match.group(1).upper()
                logger.info(f"Serie encontrada: '{serie_match}' con patrón {description}")
                break
        
        # Si no encontramos serie, buscar en SKU
        if not serie_match:
            sku_patterns = [
                (r'CARHP[A-Z]?(\d+)', 'CARHPXXX'),
                (r'HP([A-Z]?\d+[A-Z]*)', 'HPXXX'),
            ]
            
            for pattern, description in sku_patterns:
                match = re.search(pattern, sku.upper())
                if match:
                    serie_match = match.group(1)
                    logger.info(f"Serie del SKU: '{serie_match}' con patrón {description}")
                    break
        
        # 4. BUSCAR COLOR (mejorado para detectar múltiples colores)
        color_patterns = {
            'gris/negro fotográfico': 'Gris/Negro Fotográfico',
            'negro fotográfico': 'Negro Fotográfico',
            'gris': 'Gris',
            'cian': 'Cian', 'cyan': 'Cian',
            'negro': 'Negro', 'black': 'Negro', 
            'magenta': 'Magenta',
            'amarillo': 'Amarillo', 'yellow': 'Amarillo',
            'tricolor': 'Tricolor', 'color': 'Tricolor'
        }
        
        color_match = None
        for color_key, color_value in sorted(color_patterns.items(), key=len, reverse=True):
            if color_key in combined:
                color_match = color_value
                logger.info(f"Color encontrado: '{color_match}'")
                break
        
        # 5. BUSCAR CAPACIDAD
        capacity_patterns = [
            (r'(\d+)\s*ml', 'XXml'),
            (r'(\d+)\s*páginas?', 'XX páginas'),
            (r'cabezal', 'Cabezal de Impresión'),
            (r'refacción', 'Cabezal de Impresión'),  
        ]
        
        capacity_match = None
        for pattern, description in capacity_patterns:
            match = re.search(pattern, combined)
            if match:
                if pattern in [r'cabezal', r'refacción']:
                    capacity_match = "Cabezal de Impresión"
                else:
                    cap = match.group(1)
                    if 'ml' in combined:
                        capacity_match = f"{cap}ml"
                    elif 'página' in combined:
                        capacity_match = f"{cap} páginas"
                logger.info(f"Capacidad encontrada: '{capacity_match}'")
                break
        
        # 6. BUSCAR NÚMERO DE PARTE
        html_part_pattern = r'número de parte.*?<dd>([^<]+)</dd>'
        html_match = re.search(html_part_pattern, combined, re.IGNORECASE)
        part_number = None
        
        if html_match:
            part_number = html_match.group(1).strip().upper()
        else:
            part_patterns = [
                (r'\b([A-Z]\d{4}[A-Z]+)\b', 'Patrón C9371A'),
            ]
            
            for pattern, description in part_patterns:
                matches = re.findall(pattern, combined.upper())
                if matches:
                    part_number = matches[-1]
                    break
        
        # 7. RESULTADO FINAL
        result = {
            "sku": sku,
            "brand": "HP",
            "series_or_model": serie_match or "Desconocido",
            "variant_or_color": color_match or "Desconocido",
            "capacity": capacity_match or "Desconocido", 
            "part_number": part_number or "Desconocido",
            "original_title": title,
            "original_tags": tags_str,
            "is_hp_product": bool(serie_match)
        }
        
        logger.info("=== RESULTADO EXTRACCIÓN ===")
        for key, value in result.items():
            logger.info(f"{key}: {value}")
        
        return result
        
    except Exception as e:
        logger.error(f"Error extrayendo info HP: {e}")
        return None

def ask_chatgpt_professional(product_info):
    """Consulta ChatGPT con prompt simplificado usando plantillas"""
    
    system_prompt = """Eres un experto en productos HP que genera contenido profesional para e-commerce.

Tu trabajo es generar datos específicos y realistas basados en información REAL de productos HP.

FORMATO DE RESPUESTA - SOLO JSON con estos campos:

{
  "product_title": "TIPO HP Original Serie XXXX Color – Para modelo1, modelo2, modelo3 (PartNumber)",
  "product_description": "Descripción profesional realista del producto específico",
  "functionality": "Descripción específica de para qué sirve este cartucho/tinta HP",
  "technology": "Tecnología específica de HP (inkjet, láser, pigmentada, etc.)",
  "restrictions": "3 restricciones específicas de HP separadas por <br>",
  "printer_category": "Categoría real de impresoras HP (DesignJet, LaserJet, DeskJet, OfficeJet, etc.)",
  "printer_list": "Lista de modelos HP reales compatibles como <dd>modelo</dd>"
}

REGLAS CRÍTICAS:

1. TÍTULO: 
   - Incluye TIPO correcto (Tinta, Tóner, Cabezal de Impresión)
   - Usa la serie/modelo exacta proporcionada
   - Solo 3 modelos principales de impresoras HP (sin prefijo "HP" o "DesignJet")
   - Formato: "Tinta HP Original 711 Magenta – Para T120, T520, T125 (CZ131A)"

2. RESTRICCIONES: Exactamente 3 líneas específicas de HP:
   - "Compatible solo con impresoras HP especificadas.<br>No recargar el cartucho con tinta de terceros.<br>Almacenar en lugar fresco y seco."

3. PRINTER_LIST: Lista COMPLETA y EXHAUSTIVA de TODOS los modelos HP reales compatibles con esa serie específica.
   - NO solo 3 ejemplos - lista TODAS las impresoras compatibles
   - Usa modelos reales de HP que correspondan a la serie
   - Incluye TODOS los modelos de la familia/serie compatible
   - Formato: <dd>T120</dd><dd>T520</dd><dd>T125</dd><dd>T130</dd><dd>T520</dd><dd>T525</dd><dd>T530</dd>...
   - MÍNIMO 8-12 modelos por familia de impresoras HP

4. DATOS REALISTAS: No uses "Desconocido", "Impresora1", "Restricción 1". Genera datos realistas basados en la información HP real.

NO inventes números de parte - usa el proporcionado o déjalo como se indica."""

    user_prompt = f"""Información del producto HP:

SKU: {product_info['sku']}
Título Original: {product_info['original_title']}
Serie/Modelo: {product_info['series_or_model']}
Color: {product_info['variant_or_color']}
Capacidad: {product_info['capacity']}
Part Number: {product_info['part_number']}

INSTRUCCIONES ESPECÍFICAS:

1. TÍTULO: Usa la serie exacta "{product_info['series_or_model']}" y el color "{product_info['variant_or_color']}"
2. NO pongas "(Desconocido)" al final del título
3. Si el part_number es "Desconocido", no lo incluyas en el título
4. PRINTER_LIST: Genera una lista COMPLETA y EXHAUSTIVA de TODOS los modelos HP compatibles con esta serie
5. RESTRICCIONES: Usa las restricciones específicas mencionadas en el system prompt

CRÍTICO: Para PRINTER_LIST necesito TODAS las impresoras compatibles, no solo 3 ejemplos. 
Investiga y lista TODOS los modelos HP que usan cartuchos de la serie {product_info['series_or_model']}.

Ejemplo de título correcto:
"Tóner HP Original {product_info['series_or_model']} {product_info['variant_or_color']} – Para SL-M3320, SL-M3820, SL-M4020"

Genera datos REALISTAS y específicos para este producto HP. NO uses textos genéricos."""

    try:
        logger.info("Consultando ChatGPT...")
        response = client.chat.completions.create(
            model="gpt-3.5-turbo",
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt}
            ],
            max_tokens=2000,
            temperature=0.1
        )
        
        content = response.choices[0].message.content.strip()
        logger.info(f"Respuesta recibida: {len(content)} caracteres")
        
        # Limpiar respuesta JSON
        if "```json" in content:
            content = content.split("```json")[1].split("```")[0].strip()
        elif "```" in content:
            content = content.split("```")[1].split("```")[0].strip()
        
        result = json.loads(content)
        logger.info(f"JSON parseado - Título: {result['product_title'][:50]}...")
        return result
            
    except Exception as e:
        logger.error(f"Error en ChatGPT: {e}")
        return None

def fill_templates(chatgpt_data, hp_info):
    """Llena las plantillas HTML con los datos de ChatGPT"""
    
    try:
        # Leer plantillas
        templates_dir = Path(__file__).parent.parent / "templates"
        
        # Cargar CSS y HTML por separado
        with open(templates_dir / "descripcion.css", 'r', encoding='utf-8') as f:
            css_content = f.read()
        
        with open(templates_dir / "descripcion.html", 'r', encoding='utf-8') as f:
            html_content = f.read()
        
        # Escapar llaves del CSS para Python .format()
        css_escaped = css_content.replace('{', '{{').replace('}', '}}')
        
        # Combinar CSS escapado y HTML en una sola plantilla
        desc_template = f"""<style>
{css_escaped}
</style>
{html_content}"""
        
        logger.debug(f"Template combinado: {len(desc_template)} caracteres")
        logger.debug(f"Template inicio: {desc_template[:100]}")
        
        # Plantilla metafield
        with open(templates_dir / "metafield_template.html", 'r', encoding='utf-8') as f:
            meta_template = f.read()
        
        # Debug: Mostrar los datos recibidos
        logger.info(f"ChatGPT data keys: {list(chatgpt_data.keys())}")
        for key, value in chatgpt_data.items():
            logger.info(f"  {key}: {str(value)[:100]}")
        
        # Llenar plantilla descripción
        try:
            desc_html = desc_template.format(
                PRODUCT_TITLE=chatgpt_data['product_title'],
                PRODUCT_DESCRIPTION=chatgpt_data['product_description'],
                MODEL=hp_info['series_or_model'],
                PART_NUMBER=hp_info['part_number'],
                FUNCTIONALITY=chatgpt_data['functionality'],
                COLOR=hp_info['variant_or_color'],
                CAPACITY=hp_info['capacity'],
                TECHNOLOGY=chatgpt_data['technology'],
                TOP_3_PRINTERS=chatgpt_data['product_title'].split('–')[1].split('(')[0].strip() if '–' in chatgpt_data['product_title'] else "N/A",
                RESTRICTIONS=chatgpt_data['restrictions']
            )
            logger.info("Plantilla descripción llenada correctamente")
            logger.debug(f"desc_html generado: {len(desc_html)} caracteres")
            logger.debug(f"desc_html contenido: {desc_html[:200]}")
        except Exception as e:
            logger.error(f"Error llenando plantilla descripción: {e}")
            raise e
        
        # Llenar plantilla metafield
        try:
            meta_html = meta_template.format(
                PRINTER_CATEGORY=chatgpt_data['printer_category'],
                PRINTER_LIST=chatgpt_data['printer_list']
            )
            logger.info("Plantilla metafield llenada correctamente")
        except Exception as e:
            logger.error(f"Error llenando plantilla metafield: {e}")
            raise e
        
        result = {
            'product_title': chatgpt_data['product_title'],
            'description_html': desc_html,
            'accordion_html': meta_html
        }
        logger.debug(f"Resultado fill_templates - description_html: {len(result['description_html'])} caracteres")
        return result
        
    except Exception as e:
        logger.error(f"Error llenando plantillas: {e}")
        return None

def process_single_hp_product(json_path, output_path, test_sku):
    """Procesa un solo producto HP específico por SKU para testing"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"hp_chatgpt_test_{timestamp}"
    
    json_path = Path(json_path)
    output_path = Path(output_path)
    nuevo_path = output_path / "nuevo"
    
    # Setup logging
    log_dir = output_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    sink_ids = start_test_logging(str(log_dir), run_id)
    
    try:
        logger.info(f"=== MODO TEST - PROCESANDO SKU: {test_sku} ===")
        logger.info(f"JSON Path: {json_path}")
        logger.info(f"Output Path: {output_path}")
        
        # Buscar archivos JSON
        json_files = []
        if json_path.is_file():
            json_files = [json_path]
        elif json_path.is_dir():
            json_files = [f for f in json_path.rglob("*.json") if f.name != "TEST_TYPE.json"]
        
        if not json_files:
            logger.error("No se encontraron archivos JSON válidos")
            return
        
        logger.info(f"Buscando SKU {test_sku} en {len(json_files)} archivos JSON...")
        
        # Inicializar CSV
        csv_file = output_path / f"test_resultado_{test_sku}_{timestamp}.csv"
        init_csv(str(csv_file))
        
        # Buscar producto específico
        product_found = None
        source_file = None
        
        for json_file in json_files:
            logger.info(f"Revisando: {json_file.name}")
            
            try:
                # Leer JSON
                with open(json_file, 'r', encoding='utf-8') as f:
                    products_data = json.load(f)
                
                # Determinar si es un solo producto o lista
                products = products_data if isinstance(products_data, list) else [products_data]
                
                # Buscar SKU específico
                for product_data in products:
                    product_sku = product_data.get('sku', '')
                    if not product_sku:
                        variants = product_data.get('variants', [])
                        if variants and len(variants) > 0:
                            product_sku = variants[0].get('sku', '')
                    
                    if product_sku.upper() == test_sku.upper():
                        product_found = product_data
                        source_file = json_file
                        logger.success(f"OK Producto encontrado en: {json_file.name}")
                        break
                
                if product_found:
                    break
                    
            except Exception as e:
                logger.error(f"Error leyendo {json_file.name}: {e}")
                continue
        
        if not product_found:
            logger.error(f"ERROR Producto {test_sku} no encontrado en ningun archivo JSON")
            return
        
        # Procesar producto encontrado
        logger.info(f"Procesando producto: {product_found.get('title', 'Sin título')}")
        
        # 1. Extraer información HP
        hp_info = extract_hp_product_info(product_found)
        if not hp_info or not hp_info.get('is_hp_product'):
            logger.warning(f"⚠️ El producto {test_sku} no parece ser un producto HP válido")
            # Registrar como no HP en CSV
            csv_row = [
                datetime.now().isoformat(),
                test_sku,
                product_found.get('title', ''),
                "",
                "False",
                "Producto no identificado como HP",
                "",
                source_file.name if source_file else ""
            ]
            append_row(str(csv_file), csv_row)
            return
        
        # 2. Consultar ChatGPT
        logger.info(f"Consultando ChatGPT para {test_sku}...")
        chatgpt_data = ask_chatgpt_professional(hp_info)
        if not chatgpt_data:
            raise Exception("Error en consulta ChatGPT")
        
        # 3. Llenar plantillas
        chatgpt_result = fill_templates(chatgpt_data, hp_info)
        if not chatgpt_result:
            raise Exception("Error llenando plantillas")
        
        logger.info(f"Título generado: {chatgpt_result['product_title']}")
        
        # 3. Crear estructura de carpetas
        sku_path = nuevo_path / test_sku
        titulo_path = sku_path / "titulo"
        descripcion_path = sku_path / "descripcion"
        json_path_out = sku_path / "json"
        metafield_path = sku_path / "metafield_compatibilidad"
        
        for path in [titulo_path, descripcion_path, json_path_out, metafield_path]:
            path.mkdir(parents=True, exist_ok=True)
        
        # 4. Guardar archivos
        files_created = []
        
        # Título
        titulo_file = titulo_path / f"{test_sku}_titulo.txt"
        titulo_file.write_text(chatgpt_result['product_title'], encoding='utf-8')
        files_created.append("titulo")
        
        # Descripción HTML
        desc_file = descripcion_path / f"{test_sku}_html.html"
        if chatgpt_result['description_html']:
            desc_file.write_text(chatgpt_result['description_html'], encoding='utf-8')
            logger.info(f"HTML descripción guardado: {len(chatgpt_result['description_html'])} caracteres")
        else:
            logger.error(f"ERROR: description_html está vacío para {test_sku}")
        files_created.append("descripcion")
        
        # JSON producto
        json_file_out = json_path_out / f"{test_sku}_product.json"
        json_file_out.write_text(json.dumps(product_found, indent=2, ensure_ascii=False), encoding='utf-8')
        files_created.append("json")
        
        # Metafield compatibilidad
        meta_file = metafield_path / f"{test_sku}_compatibilidad.html"
        meta_file.write_text(chatgpt_result['accordion_html'], encoding='utf-8')
        files_created.append("metafield")
        
        # Registrar éxito en CSV
        csv_row = [
            datetime.now().isoformat(),
            test_sku,
            product_found.get('title', ''),
            chatgpt_result['product_title'],
            "True",
            "",
            ",".join(files_created),
            source_file.name if source_file else ""
        ]
        append_row(str(csv_file), csv_row)
        
        logger.success(f"OK PROCESAMIENTO COMPLETADO:")
        logger.success(f"   - SKU: {test_sku}")
        logger.success(f"   - Título: {chatgpt_result['product_title']}")
        logger.success(f"   - Archivos creados: {', '.join(files_created)}")
        logger.success(f"   - Carpeta: {sku_path}")
        
    except Exception as e:
        logger.error(f"ERROR Error procesando {test_sku}: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
        # Registrar error en CSV si el CSV existe
        if 'csv_file' in locals():
            error_msg = str(e)
            csv_row = [
                datetime.now().isoformat(),
                test_sku,
                product_found.get('title', '') if 'product_found' in locals() else '',
                "",
                "False",
                error_msg,
                "",
                source_file.name if 'source_file' in locals() and source_file else ""
            ]
            append_row(str(csv_file), csv_row)
            
    finally:
        stop_test_logging(sink_ids)

def process_all_hp_products(json_path, output_path):
    """Procesa todos los productos HP con ChatGPT"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"hp_chatgpt_production_{timestamp}"
    
    json_path = Path(json_path)
    output_path = Path(output_path)
    nuevo_path = output_path / "nuevo"
    
    # Setup logging
    log_dir = output_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    sink_ids = start_test_logging(str(log_dir), run_id)
    
    try:
        logger.info(f"=== MODO PRODUCCIÓN - PROCESANDO TODOS LOS PRODUCTOS HP ===")
        logger.info(f"JSON Path: {json_path}")
        logger.info(f"Output Path: {output_path}")
        
        # Buscar archivos JSON
        json_files = []
        if json_path.is_file():
            json_files = [json_path]
        elif json_path.is_dir():
            json_files = [f for f in json_path.rglob("*.json") if f.name != "TEST_TYPE.json"]
        
        if not json_files:
            logger.error("No se encontraron archivos JSON válidos")
            return
        
        logger.info(f"Procesando {len(json_files)} archivos JSON...")
        
        # Inicializar CSV
        csv_file = output_path / f"resultado_produccion_{timestamp}.csv"
        init_csv(str(csv_file))
        
        # Contadores
        total_products = 0
        processed_products = 0
        hp_products = 0
        errors = 0
        
        # Procesar cada archivo JSON
        for json_file in json_files:
            logger.info(f"Procesando archivo: {json_file.name}")
            
            try:
                # Leer JSON
                with open(json_file, 'r', encoding='utf-8') as f:
                    products_data = json.load(f)
                
                # Determinar si es un solo producto o lista
                products = products_data if isinstance(products_data, list) else [products_data]
                
                for product_data in products:
                    total_products += 1
                    
                    try:
                        sku = product_data.get('sku', '')
                        title = product_data.get('title', '')
                        
                        logger.info(f"Producto {total_products}: {sku} - {title[:50]}...")
                        
                        # 1. Extraer información HP
                        hp_info = extract_hp_product_info(product_data)
                        if not hp_info or not hp_info.get('is_hp_product'):
                            logger.info(f"   Saltando producto no-HP: {sku}")
                            continue
                        
                        hp_products += 1
                        
                        # 2. Consultar ChatGPT
                        logger.info(f"   Consultando ChatGPT para {sku}...")
                        chatgpt_data = ask_chatgpt_professional(hp_info)
                        if not chatgpt_data:
                            raise Exception("Error en consulta ChatGPT")
                        
                        # 3. Llenar plantillas
                        chatgpt_result = fill_templates(chatgpt_data, hp_info)
                        if not chatgpt_result:
                            raise Exception("Error llenando plantillas")
                        
                        logger.info(f"   Título: {chatgpt_result['product_title'][:60]}...")
                        
                        # 3. Crear estructura de carpetas
                        sku_path = nuevo_path / sku
                        titulo_path = sku_path / "titulo"
                        descripcion_path = sku_path / "descripcion"
                        json_path_out = sku_path / "json"
                        metafield_path = sku_path / "metafield_compatibilidad"
                        
                        for path in [titulo_path, descripcion_path, json_path_out, metafield_path]:
                            path.mkdir(parents=True, exist_ok=True)
                        
                        # 4. Guardar archivos
                        files_created = []
                        
                        # Título
                        titulo_file = titulo_path / f"{sku}_titulo.txt"
                        titulo_file.write_text(chatgpt_result['product_title'], encoding='utf-8')
                        files_created.append("titulo")
                        
                        # Descripción HTML
                        desc_file = descripcion_path / f"{sku}_html.html"
                        logger.debug(f"[{sku}] Escribiendo HTML con {len(chatgpt_result['description_html'])} caracteres a: {desc_file}")
                        desc_file.write_text(chatgpt_result['description_html'], encoding='utf-8')
                        files_created.append("descripcion")
                        
                        # JSON producto
                        json_file_out = json_path_out / f"{sku}_product.json"
                        json_file_out.write_text(json.dumps(product_data, indent=2, ensure_ascii=False), encoding='utf-8')
                        files_created.append("json")
                        
                        # Metafield compatibilidad
                        meta_file = metafield_path / f"{sku}_compatibilidad.html"
                        meta_file.write_text(chatgpt_result['accordion_html'], encoding='utf-8')
                        files_created.append("metafield")
                        
                        # Registrar éxito en CSV
                        csv_row = [
                            datetime.now().isoformat(),
                            sku,
                            title,
                            chatgpt_result['product_title'],
                            "True",
                            "",
                            ",".join(files_created),
                            json_file.name
                        ]
                        append_row(str(csv_file), csv_row)
                        
                        processed_products += 1
                        logger.success(f"   OK Procesado: {sku}")
                        
                        # Progreso cada 10 productos
                        if processed_products % 10 == 0:
                            logger.info(f"PROGRESO: {processed_products}/{hp_products} productos HP procesados")
                        
                    except Exception as e:
                        errors += 1
                        error_msg = str(e)
                        logger.error(f"   ERROR en {sku}: {error_msg}")
                        
                        # Registrar error en CSV
                        csv_row = [
                            datetime.now().isoformat(),
                            sku,
                            title,
                            "",
                            "False",
                            error_msg,
                            "",
                            json_file.name
                        ]
                        append_row(str(csv_file), csv_row)
                        continue
                        
            except Exception as e:
                logger.error(f"Error procesando archivo {json_file.name}: {e}")
                errors += 1
        
        # Reporte final
        logger.success(f"")
        logger.success(f"=== PRODUCCIÓN COMPLETADA ===")
        logger.success(f"Total productos analizados: {total_products}")
        logger.success(f"Productos HP identificados: {hp_products}")  
        logger.success(f"Productos procesados exitosamente: {processed_products}")
        logger.success(f"Errores: {errors}")
        logger.success(f"Archivos creados en: {nuevo_path}")
        logger.success(f"CSV resultado: {csv_file}")
        
    except Exception as e:
        logger.error(f"Error general en modo producción: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
    finally:
        stop_test_logging(sink_ids)

def process_first_3_hp_products(json_path, output_path):
    """Procesa los primeros 3 productos HP encontrados para prueba automática"""
    
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    run_id = f"hp_chatgpt_auto3_{timestamp}"
    
    json_path = Path(json_path)
    output_path = Path(output_path)
    nuevo_path = output_path / "nuevo"
    
    # Setup logging
    log_dir = output_path / "logs"
    log_dir.mkdir(parents=True, exist_ok=True)
    sink_ids = start_test_logging(str(log_dir), run_id)
    
    try:
        logger.info(f"=== MODO AUTO-PRUEBA - PROCESANDO PRIMEROS 450 PRODUCTOS HP ===")
        logger.info(f"JSON Path: {json_path}")
        logger.info(f"Output Path: {output_path}")
        
        # Buscar archivos JSON
        json_files = []
        if json_path.is_file():
            json_files = [json_path]
        elif json_path.is_dir():
            json_files = [f for f in json_path.rglob("*.json") if f.name != "TEST_TYPE.json"]
        
        if not json_files:
            logger.error("No se encontraron archivos JSON válidos")
            return
        
        logger.info(f"Buscando primeros 450 productos HP en {len(json_files)} archivos JSON...")
        
        # Inicializar CSV
        csv_file = output_path / f"test_auto3_{timestamp}.csv"
        init_csv(str(csv_file))
        
        # Contadores
        found_hp_products = []
        total_checked = 0
        
        # Buscar primeros 3 productos HP
        for json_file in json_files:
            logger.info(f"Revisando archivo: {json_file.name}")
            
            try:
                # Leer JSON
                with open(json_file, 'r', encoding='utf-8') as f:
                    products_data = json.load(f)
                
                # Determinar si es un solo producto o lista
                products = products_data if isinstance(products_data, list) else [products_data]
                
                for product_data in products:
                    if len(found_hp_products) >= 450:
                        break
                        
                    total_checked += 1
                    sku = product_data.get('sku', '')
                    if not sku:
                        variants = product_data.get('variants', [])
                        if variants and len(variants) > 0:
                            sku = variants[0].get('sku', '')
                    
                    # Verificar si es producto HP
                    hp_info = extract_hp_product_info(product_data)
                    if hp_info and hp_info.get('is_hp_product'):
                        found_hp_products.append({
                            'sku': sku,
                            'product_data': product_data,
                            'hp_info': hp_info,
                            'source_file': json_file
                        })
                        logger.info(f"HP producto encontrado ({len(found_hp_products)}/450): {sku}")
                
                if len(found_hp_products) >= 450:
                    break
                    
            except Exception as e:
                logger.error(f"Error leyendo {json_file.name}: {e}")
                continue
        
        if len(found_hp_products) == 0:
            logger.error("No se encontraron productos HP en los archivos")
            return
        
        logger.info(f"Encontrados {len(found_hp_products)} productos HP de {total_checked} revisados")
        logger.info("Iniciando procesamiento con ChatGPT...")
        
        # Procesar cada producto encontrado
        for i, hp_product in enumerate(found_hp_products, 1):
            sku = hp_product['sku']
            product_data = hp_product['product_data']
            hp_info = hp_product['hp_info']
            source_file = hp_product['source_file']
            
            try:
                logger.info(f"Procesando producto {i}/3: {sku}")
                
                # Consultar ChatGPT
                logger.info(f"   Consultando ChatGPT para {sku}...")
                chatgpt_data = ask_chatgpt_professional(hp_info)
                if not chatgpt_data:
                    raise Exception("Error en consulta ChatGPT")
                
                # Llenar plantillas
                chatgpt_result = fill_templates(chatgpt_data, hp_info)
                if not chatgpt_result:
                    raise Exception("Error llenando plantillas")
                
                logger.info(f"   Titulo: {chatgpt_result['product_title'][:60]}...")
                
                # Crear estructura de carpetas
                sku_path = nuevo_path / sku
                titulo_path = sku_path / "titulo"
                descripcion_path = sku_path / "descripcion"
                json_path_out = sku_path / "json"
                metafield_path = sku_path / "metafield_compatibilidad"
                
                for path in [titulo_path, descripcion_path, json_path_out, metafield_path]:
                    path.mkdir(parents=True, exist_ok=True)
                
                # Guardar archivos
                files_created = []
                
                # Título
                titulo_file = titulo_path / f"{sku}_titulo.txt"
                titulo_file.write_text(chatgpt_result['product_title'], encoding='utf-8')
                files_created.append("titulo")
                
                # Descripción HTML
                desc_file = descripcion_path / f"{sku}_html.html"
                logger.debug(f"[{sku}] Escribiendo HTML con {len(chatgpt_result['description_html'])} caracteres a: {desc_file}")
                desc_file.write_text(chatgpt_result['description_html'], encoding='utf-8')
                files_created.append("descripcion")
                
                # JSON producto
                json_file_out = json_path_out / f"{sku}_product.json"
                json_file_out.write_text(json.dumps(product_data, indent=2, ensure_ascii=False), encoding='utf-8')
                files_created.append("json")
                
                # Metafield compatibilidad
                meta_file = metafield_path / f"{sku}_compatibilidad.html"
                meta_file.write_text(chatgpt_result['accordion_html'], encoding='utf-8')
                files_created.append("metafield")
                
                # Registrar éxito en CSV
                csv_row = [
                    datetime.now().isoformat(),
                    sku,
                    product_data.get('title', ''),
                    chatgpt_result['product_title'],
                    "True",
                    "",
                    ",".join(files_created),
                    source_file.name
                ]
                append_row(str(csv_file), csv_row)
                
                logger.success(f"   OK Procesado: {sku}")
                
            except Exception as e:
                error_msg = str(e)
                logger.error(f"   ERROR en {sku}: {error_msg}")
                
                # Registrar error en CSV
                csv_row = [
                    datetime.now().isoformat(),
                    sku,
                    product_data.get('title', ''),
                    "",
                    "False",
                    error_msg,
                    "",
                    source_file.name
                ]
                append_row(str(csv_file), csv_row)
        
        # Reporte final
        logger.success(f"")
        logger.success(f"=== AUTO-PRUEBA COMPLETADA ===")
        logger.success(f"Productos procesados: {len(found_hp_products)}")
        logger.success(f"Archivos creados en: {nuevo_path}")
        logger.success(f"CSV resultado: {csv_file}")
        
    except Exception as e:
        logger.error(f"Error general en auto-prueba: {e}")
        import traceback
        logger.error(f"Traceback: {traceback.format_exc()}")
        
    finally:
        stop_test_logging(sink_ids)

if __name__ == "__main__":
    print("Generador Profesional HP con ChatGPT")
    print("=" * 50)
    
    json_path = input("Ruta de archivos JSON: ").strip().strip('"')
    output_path = input("Ruta de salida: ").strip().strip('"')
    
    if not json_path or not output_path:
        print("Rutas requeridas")
        exit(1)
    
    # Verificar modo de operación
    mode = input("Modo (test/auto3/produccion): ").strip().lower()
    
    if mode == "test":
        test_sku = input("SKU a procesar: ").strip().upper()
        if not test_sku:
            print("SKU requerido para modo test")
            exit(1)
        process_single_hp_product(json_path, output_path, test_sku)
    elif mode == "auto3":
        print("INICIANDO AUTO-PRUEBA CON PRIMEROS 3 PRODUCTOS HP...")
        process_first_3_hp_products(json_path, output_path)
    elif mode == "produccion":
        print("INICIANDO MODO PRODUCCION...")
        print("ESTO PROCESARA TODOS LOS PRODUCTOS HP CON CHATGPT")
        confirm = input("Continuar? (si/no): ").strip().lower()
        if confirm in ['si', 'yes', 's', 'y']:
            process_all_hp_products(json_path, output_path)
        else:
            print("Operacion cancelada")
    else:
        print("Modo no valido. Use 'test', 'auto3' o 'produccion'")
        exit(1)
