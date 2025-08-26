# csv.py - Funciones para manejo de CSV
import csv
import os
from datetime import datetime

def init_csv(csv_path):
    # If a relative path was passed, treat it as relative to the repository root
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    if not os.path.isabs(csv_path):
        csv_path = os.path.join(repo_root, csv_path)

    # Ensure directory exists (avoid FileNotFoundError when parent dir is missing)
    dirpath = os.path.dirname(csv_path)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)

    if not os.path.exists(csv_path):
        with open(csv_path, 'w', newline='', encoding='utf-8') as f:
            writer = csv.writer(f)
            # Header solicitado: solo columnas necesarias y nombres exactos
            writer.writerow([
                'SKU', 'Nombre', 'Fecha', 'Descripcion', 'Metafield_Caracteristicas', 'Metafield_InfoAdicional', 'Archivo_JSON'
            ])

def append_row(csv_path, row):
    # Normalize path to repo root for relative paths
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))
    if not os.path.isabs(csv_path):
        csv_path = os.path.join(repo_root, csv_path)

    dirpath = os.path.dirname(csv_path)
    if dirpath:
        os.makedirs(dirpath, exist_ok=True)
    with open(csv_path, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow(row)
