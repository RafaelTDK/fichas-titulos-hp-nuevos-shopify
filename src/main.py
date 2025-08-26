# main.py - Menú principal y flujo general del proyecto
import sys
import os
from datetime import datetime
from loguru import logger
import requests

from dotenv import load_dotenv
load_dotenv()

from shopify.api import get_product_by_sku, get_all_products, get_products_batch, check_connection
from shopify.metafields import fetch_all_metafields
from utils.csv import init_csv, append_row
from utils.files import save_product_json, save_product_assets, write_lote
from utils.logging import start_test_logging, stop_test_logging

# Configuración de logs: sólo consola por defecto.
# Los logs en archivo (detailed + summary) se crean cuando se inicia un Test/Producción
# mediante `start_test_logging(log_dir_root, test_timestamp)` para evitar crear archivos
# al arrancar el menú.
logger.remove()
logger.add(sys.stdout, level="INFO", format="{time:HH:mm:ss} | {level} | {message}")

CSV_PATH = os.path.join('data', 'productos', 'productos_descargados.csv')
init_csv(CSV_PATH)


def comprobar_conexion():
    """Wrapper que usa shopify.api.check_connection para verificar la API."""
    check_connection()


def generar_hp_chatgpt():
    """Generador HP profesional con ChatGPT"""
    import subprocess
    from pathlib import Path
    
    logger.info("=== GENERADOR HP CON CHATGPT ===")
    logger.info("")
    logger.info("1. Test - Procesar un solo producto")
    logger.info("2. Producción - Procesar todos los productos")
    logger.info("0. Volver al menú principal")
    
    sub_opcion = input("Selecciona opción: ").strip()
    
    if sub_opcion == "0":
        return
    elif sub_opcion not in ["1", "2"]:
        logger.warning("Opción inválida")
        return
    
    # Solicitar rutas
    json_path = input("Ruta de archivos JSON: ").strip().strip('"')
    if not json_path:
        logger.error("Ruta JSON requerida")
        return
    
    output_path = input("Ruta de salida: ").strip().strip('"')
    if not output_path:
        logger.error("Ruta de salida requerida")
        return
    
    # Para test, solicitar SKU específico
    test_sku = None
    if sub_opcion == "1":
        test_sku = input("SKU a procesar (ej: CARHPD2230): ").strip().upper()
        if not test_sku:
            logger.error("SKU requerido para modo test")
            return
        logger.info(f"Modo TEST - procesando solo SKU: {test_sku}")
    
    logger.info(f"JSON: {json_path}")
    logger.info(f"Output: {output_path}")
    logger.info("")
    
    confirm = input("¿Continuar? (y/N): ").strip().lower()
    if confirm != 'y':
        logger.info("Cancelado")
        return
    
    try:
        # Ejecutar el script como subprocess
        script_path = Path(__file__).parent.parent / "scripts" / "generate_hp_chatgpt.py"
        cmd = [sys.executable, str(script_path)]
        
        # Configurar las entradas para el subprocess
        process = subprocess.Popen(
            cmd,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            universal_newlines=True,
            bufsize=1
        )
        
        # Enviar las rutas como input, incluyendo el SKU de test si aplica
        if sub_opcion == "1":
            inputs = f"{json_path}\n{output_path}\ntest\n{test_sku}\n"
        else:
            inputs = f"{json_path}\n{output_path}\nproduccion\n"
        
        # Ejecutar y mostrar output en tiempo real
        for line in process.communicate(input=inputs)[0].splitlines():
            print(line)
            
    except Exception as e:
        logger.error(f"Error en generación: {e}")


def main_menu():
    while True:
        logger.info("--- Menú Principal ---")
        logger.info("1. Test")
        logger.info("2. Producción")
        logger.info("3. Comprobar conexión API")
        logger.info("4. Generar contenido HP con ChatGPT")
        logger.info("0. Salir")
        opcion = input("Selecciona una opción: ")
        if opcion == "1":
            test_menu()
        elif opcion == "2":
            logger.info("Funcionalidad de producción aún no implementada.")
        elif opcion == "3":
            comprobar_conexion()
        elif opcion == "4":
            generar_hp_chatgpt()
        elif opcion == "0":
            logger.info("Saliendo...")
            break
        else:
            logger.warning("Opción inválida.")


def test_menu():
    """Menu de test: ejecuta los scripts en `scripts/` para mantener una sola fuente de verdad.

    En lugar de duplicar la lógica aquí, llamamos a los entrypoints:
    - scripts/download_by_sku_shopify.py --sku <SKU>
    - scripts/download_all_products_shopify.py
    - scripts/download_batch_shopify.py --start 0 --count <N>
    """
    import subprocess

    def run_and_stream(cmd):
        """Run cmd as subprocess and stream stdout/stderr lines to the logger in real time."""
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, universal_newlines=True, bufsize=1)
        try:
            for line in p.stdout:
                # Strip trailing newlines and log so it appears in the main terminal
                logger.info(line.rstrip())
        except Exception:
            pass
        finally:
            p.wait()
        return p.returncode

    logger.info("--- Test (scripts) ---")
    logger.info("1. Descargar producto por SKU")
    logger.info("2. Descargar todos los productos")
    logger.info("3. Descargar cantidad específica desde el inicio")
    logger.info("4. Filtrar productos locales (interactivo)")
    logger.info("0. Volver")
    opcion = input("Selecciona una opción: ")

    python = sys.executable or 'python'
    # usar '-u' para forzar modo no-buffered en el intérprete hijo y que los prints
    # se transmitan en tiempo real al proceso padre
    if opcion == "1":
        sku = input("Introduce el SKU: ")
        cmd = [python, '-u', os.path.join('scripts', 'download_by_sku_shopify.py'), '--sku', sku]
        logger.info(f"Ejecutando: {' '.join(cmd)}")
        run_and_stream(cmd)
    elif opcion == "2":
        cmd = [python, '-u', os.path.join('scripts', 'download_all_products_shopify.py')]
        logger.info(f"Ejecutando: {' '.join(cmd)}")
        run_and_stream(cmd)
    elif opcion == "3":
        try:
            cantidad = int(input("Cantidad de productos a descargar: "))
        except ValueError:
            logger.warning("Cantidad inválida")
            return
        cmd = [python, '-u', os.path.join('scripts', 'download_batch_shopify.py'), '--start', '0', '--count', str(cantidad)]
        logger.info(f"Ejecutando: {' '.join(cmd)}")
        run_and_stream(cmd)
    elif opcion == "4":
        # Lanzar el filtro interactivo sobre una carpeta de test
        test_dir = input('Ruta a carpeta de productos (ruta completa D:\\...\\productos o relativa test/...): ').strip()
        if not test_dir:
            logger.warning('Ruta vacía, cancelando')
            return
        # Convert to absolute path if relative
        if not os.path.isabs(test_dir):
            test_dir = os.path.abspath(test_dir)
        cmd = [python, '-u', os.path.join('scripts', 'filter_local_products.py'), '--test-dir', test_dir]
        logger.info(f"Ejecutando: {' '.join(cmd)}")
        run_and_stream(cmd)
    elif opcion == "0":
        return
    else:
        logger.warning("Opción inválida.")


# Note: las funciones de descarga fueron movidas a scripts/ y a módulos reutilizables;
# el menú ahora lanza los scripts correspondientes en `scripts/` para evitar duplicación


if __name__ == "__main__":
    # Arranque interactivo: el menú es la única entrada desde la CLI
    main_menu()
