# Sistema HP ChatGPT - Generación de Contenido Profesional para Shopify

Sistema completo para generar contenido profesional de productos HP usando ChatGPT e integrarlo con Shopify. Automatiza la creación de títulos, descripciones y listas de compatibilidad de impresoras.

## Características Principales

- **Generación con ChatGPT**: Integración con OpenAI GPT-3.5-turbo para contenido profesional
- **Procesamiento masivo**: Capacidad de procesar cientos de productos HP
- **Templates HTML/CSS**: Sistema de plantillas separadas para desarrollo y producción
- **Filtrado inteligente**: Filtra automáticamente solo productos HP y consumibles
- **Upload a Shopify**: Sistema GraphQL para actualizar productos en Shopify
- **Logging completo**: Trazabilidad completa de todo el proceso
- **Modo test/producción**: Verificación segura antes de cambios reales

## Arquitectura del Sistema

```
┌─────────────────────────────────────────────────────────────┐
│                     MAIN.PY (Orquestador)                  │
├─────────────────────────────────────────────────────────────┤
│  1. Test Menu          │  4. ChatGPT Generator              │
│     - Download by SKU  │     - Single product               │
│     - Download batch   │     - Mass processing              │
│     - Download all     │     - Auto3 mode (450 products)   │
│     - Filter local     │                                    │
└─────────────────────────────────────────────────────────────┘
                              │
        ┌─────────────────────┼─────────────────────┐
        │                     │                     │
┌───────▼──────┐    ┌─────────▼─────────┐    ┌─────▼──────┐
│   SHOPIFY    │    │     CHATGPT       │    │  UTILITIES │
│   MODULES    │    │    GENERATOR      │    │  MODULES   │
│              │    │                   │    │            │
│ - API calls  │    │ - HP detection    │    │ - CSV      │
│ - GraphQL    │    │ - OpenAI API      │    │ - Files    │
│ - Metafields │    │ - Templates       │    │ - Logging  │
└──────────────┘    └───────────────────┘    └────────────┘
```

## Estructura del Proyecto

```
fichas-titulos-hp-nuevos-shopify/
├── src/                              # Módulos principales
│   ├── main.py                       # Punto de entrada y menús
│   ├── shopify/                      # API de Shopify
│   │   ├── api.py                    # REST API calls
│   │   └── metafields.py            # Manejo de metafields
│   └── utils/                        # Utilidades compartidas
│       ├── csv.py                    # Manejo de CSV
│       ├── files.py                  # Operaciones de archivos
│       └── logging.py               # Sistema de logs
├── scripts/                          # Scripts especializados
│   ├── generate_hp_chatgpt.py       # Motor de generación ChatGPT
│   ├── upload_to_shopify.py         # Upload de productos a Shopify
│   ├── download_*.py                # Scripts de descarga
│   ├── filter_local_products.py     # Filtrado interactivo
│   └── filter_local_headless.py     # Motor de filtrado
├── templates/                        # Plantillas HTML/CSS
│   ├── descripcion.html             # Template principal
│   ├── descripcion.css              # Estilos CSS
│   └── metafield_template.html      # Template metafield
├── data/                            # Datos y resultados
└── test/                            # Resultados de pruebas
```

## Instalación y Configuración

### 1. Clonar el repositorio
```bash
git clone https://github.com/tu-usuario/fichas-titulos-hp-nuevos-shopify.git
cd fichas-titulos-hp-nuevos-shopify
```

### 2. Instalar dependencias
```bash
pip install -r requirements.txt
```

### 3. Configurar variables de entorno
Crear archivo `.env` en la raíz:
```env
# Shopify API
SHOPIFY_SHOP_NAME=tu-tienda
SHOPIFY_ACCESS_TOKEN=tu-token-de-acceso
SHOPIFY_API_VERSION=2023-10

# OpenAI API
OPENAI_API_KEY=tu-api-key-openai
```

### 4. Ejecutar el sistema
```bash
python src/main.py
```

## Flujo de Trabajo Completo

### 1. Descarga de Productos de Shopify
```
Menu Principal → 1. Test → Opciones 1-3
- Descarga por SKU específico
- Descarga por lotes 
- Descarga todos los productos
```

### 2. Filtrado de Productos HP
```
Menu Principal → 1. Test → 4. Filtrar productos locales
- Filtra solo productos HP y Consumibles
- Genera carpeta process_local_TIMESTAMP/
- Crea filtered_products.json
```

### 3. Generación de Contenido con ChatGPT
```
Menu Principal → 4. Generar contenido HP con ChatGPT
Modos disponibles:
- Test: Un solo producto
- Producción: Todos los productos
```

### 4. Upload a Shopify (Opcional)
```bash
python scripts/upload_to_shopify.py
- Modo TEST: Verifica sin modificar
- Modo PRODUCCIÓN: Actualiza productos realmente
```

## Sistema de Generación ChatGPT

### Características del Motor ChatGPT:
- **Detección HP**: Identifica automáticamente productos HP por SKU, título y vendor
- **Prompts optimizados**: Genera contenido profesional y realista
- **Listas de compatibilidad**: Crea listas exhaustivas de impresoras compatibles
- **Templates HTML**: Combina automáticamente CSS y HTML para el output final
- **Procesamiento masivo**: Modo "auto3" para procesar 450 productos

### Resultados comprobados:
- **450 productos procesados** en modo automático
- **400 exitosos** (88.9% de tasa de éxito)
- **50 errores** (principalmente por límites de API)

### Salida generada por producto:
```
CARHPD2230/
├── titulo/
│   └── CARHPD2230_titulo.txt
├── descripcion/
│   └── CARHPD2230_html.html          # HTML completo con CSS integrado
├── json/
│   └── CARHPD2230_product.json       # Datos originales del producto
└── metafield_compatibilidad/
    └── CARHPD2230_compatibilidad.html # Lista de impresoras compatibles
```

## Sistema de Upload a Shopify

### Características:
- **GraphQL API**: Utiliza GraphQL para actualizaciones eficientes
- **Busca por SKU**: Encuentra automáticamente productos en Shopify
- **Triple actualización**: Título + Descripción + Metafield
- **Modo seguro**: TEST mode para verificar antes de cambios reales

### Uso:
```bash
python scripts/upload_to_shopify.py
```

El script procesa archivos CSV generados por ChatGPT y:
1. Busca cada producto en Shopify por SKU
2. Extrae título del HTML generado
3. Actualiza descripción completa
4. Agrega metafield con compatibilidad de impresoras

## Scripts Disponibles

| Script | Función | Uso desde main.py |
|--------|---------|-------------------|
| `src/main.py` | Menú principal y orquestador | Punto de entrada |
| `generate_hp_chatgpt.py` | Motor de generación ChatGPT | Opción 4 del menú |
| `upload_to_shopify.py` | Upload de productos generados | Ejecutar directamente |
| `download_*.py` | Descarga desde Shopify | Opciones 1-3 del Test |
| `filter_local_*.py` | Filtrado de productos HP | Opción 4 del Test |

## Resultados y Estadísticas

### Procesamiento masivo verificado:
- **Total procesados**: 450 productos HP
- **Exitosos**: 400 productos
- **Errores**: 50 productos  
- **Tasa de éxito**: 88.9%
- **Tiempo promedio**: ~2-3 minutos por producto

### Calidad del contenido:
- Títulos profesionales generados
- Descripciones técnicas detalladas
- Listas exhaustivas de impresoras compatibles (8-12+ modelos por familia)
- HTML/CSS profesional integrado
- Metafields correctamente estructurados

## Tecnologías Utilizadas

- **Python 3.11+**
- **OpenAI GPT-3.5-turbo** - Generación de contenido
- **Shopify API REST/GraphQL** - Integración con tienda
- **Loguru** - Sistema de logging
- **Pandas** - Procesamiento de datos
- **Requests** - HTTP client
- **python-dotenv** - Configuración de entorno

## Configuración Avanzada

### Variables de entorno opcionales:
```env
# Límites de procesamiento
BATCH_SIZE=50
MAX_RETRIES=3
REQUEST_TIMEOUT=30

# Logging
LOG_LEVEL=INFO
ENABLE_DEBUG=false
```

### Personalización de templates:
Los templates en `templates/` pueden editarse para personalizar el output:
- `descripcion.html`: Estructura principal del producto
- `descripcion.css`: Estilos CSS profesionales
- `metafield_template.html`: Lista de compatibilidad

## Seguridad

- Archivo .env protegido: Nunca incluir en repositorio
- Modo TEST: Verificación segura antes de cambios
- Rate limiting: Respeta límites de API
- Error handling: Manejo robusto de errores

## Solución de Problemas

### Error: "Variables SHOPIFY_* obligatorias"
- Verificar que existe el archivo `.env`
- Confirmar que las variables están correctamente definidas

### Error: "OpenAI API key not found"
- Agregar `OPENAI_API_KEY` al archivo `.env`
- Verificar que la API key es válida

### Error: "Producto no encontrado en Shopify"
- El SKU puede no existir en la tienda
- Verificar que el producto esté publicado

## Soporte

Para reportar problemas o sugerencias:
1. Crear issue en GitHub
2. Incluir logs relevantes
3. Describir pasos para reproducir el problema

---

**Desarrollado para automatizar la gestión de productos HP en Shopify**
