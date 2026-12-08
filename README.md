# Análisis de reseñas de productos con NLP, Machine Learning y un agente de IA

**Materia:** Tópicos y Programación Avanzada
**Tecnologías:** Python, NLP, scikit-learn, FastAPI, React + TypeScript, Gemini

Aplicación web que predice la calificación (1 a 5 estrellas) de reseñas de productos en español. Este repositorio corresponde al **proyecto final (segundo parcial)**: sobre la aplicación del primer parcial se agrega un **agente de IA auditor de reseñas**.

## Versión del proyecto base

El proyecto base es el del primer parcial, en el commit [`25e6f08`](https://github.com/Alejandrodelosrios/primerproyectotopicos/commit/25e6f08) del repositorio `Alejandrodelosrios/primerproyectotopicos`. En este repositorio está marcado con la etiqueta `v1-primer-parcial`. Todo lo que se agregó después (carpeta `backend/app/agents/`, endpoints `/agent/*` y las vistas del agente en el frontend) corresponde al segundo parcial, en la rama `feature/agente-auditor`.

## Qué hace el agente

**Tarea:** atender solicitudes sobre reseñas de productos. El usuario escribe un mensaje y, de forma opcional, adjunta un CSV.

**Entrada:**

- `mensaje`: texto de hasta 1000 caracteres (obligatorio).
- `archivo`: CSV con las columnas `review_text` y `rating` (opcional).

**Qué decide el modelo de lenguaje (Gemini)** según la solicitud:

| Situación | Comportamiento |
|---|---|
| Falta información (por ejemplo, pide auditar y no adjunta archivo) | Pide el dato que falta |
| Pide la puntuación de una reseña | Usa la herramienta `predecir_resena` (modelo del primer parcial) |
| Adjunta un CSV y pide auditarlo | Usa la herramienta `auditar_archivo` |
| Solicitud fuera de su alcance | Rechaza con una frase breve y recuerda qué puede hacer |

**Resultado verificable:** la predicción con la probabilidad de cada puntuación, o un reporte de auditoría con cifras calculadas por el código (MAE, aciertos exactos, aciertos dentro de ±1 estrella, distribución real vs. predicha y tabla de discrepancias con su causa).

**Patrones de diseño agéntico utilizados:** *Tool use* y *Prompt chaining*.

**Límites y registro:**

- Se valida el mensaje (no vacío, máximo 1000 caracteres) y el archivo (extensión `.csv`, tamaño máximo, columnas requeridas y filas válidas).
- Cada ejecución puede usar como máximo 4 llamadas a herramientas y 6 turnos con el modelo de lenguaje.
- Cada ejecución genera un registro `logs/<run_id>.jsonl` con la ruta elegida, las herramientas usadas, sus resultados y los errores.

## Arquitectura

```text
.
├── backend/
│   ├── app/
│   │   ├── main.py            # Aplicación FastAPI
│   │   ├── core/              # Configuración y rutas
│   │   ├── routers/           # health, models, predict, preprocess, agent
│   │   ├── schemas/           # Modelos de entrada y salida
│   │   ├── services/          # Carga del modelo y servicios NLP
│   │   └── agents/            # Agente: herramientas, cadena de auditoría y registro
│   └── tests/                 # Pruebas del backend y del agente
├── frontend/
│   └── src/
│       ├── pages/             # PaginaAgente, PaginaEjecucion, PaginaAnalisis
│       ├── components/        # Formulario, respuesta, reporte y línea de tiempo
│       └── services/          # Llamadas a la API (agent.ts, reviews.ts, models.ts)
├── src/                       # NLP y entrenamiento del primer parcial
│   ├── nlp/
│   └── models/
├── scripts/                   # run_pipeline.py, eda_report.py
├── models/                    # pipeline.joblib y métricas
├── data/                      # Datos (ignorados por git)
├── docs/                      # Informe y evidencias
├── logs/                      # Registros de ejecución del agente (ignorado por git)
├── storage/                   # CSV subidos al agente (ignorado por git)
├── .env.example               # Plantilla de configuración
└── requirements.txt
```

## Instalación

### Requisitos previos

- Python 3.11 o superior (probado con 3.12).
- Node.js y npm.
- Git.
- Una clave de API de Gemini (se obtiene en [Google AI Studio](https://aistudio.google.com/)).

### 1. Clonar el repositorio

```bash
git clone <URL_DEL_REPOSITORIO>
cd segundoproyectotopicos
git checkout feature/agente-auditor
```

### 2. Crear el entorno virtual

```bash
python -m venv venv
```

Activación en Windows (PowerShell o CMD):

```bash
venv\Scripts\activate
```

Activación en Linux/macOS:

```bash
source venv/bin/activate
```

### 3. Instalar dependencias de Python

```bash
python -m pip install -r requirements.txt
```

### 4. Descargar el modelo de spaCy para español

```bash
python -m spacy download es_core_news_sm
```

### 5. Instalar dependencias del frontend

```bash
cd frontend
npm install
cd ..
```

## Configuración

### Variables de entorno

Copia la plantilla y completa la clave de Gemini:

```bash
# Windows
copy .env.example .env

# Linux/macOS
cp .env.example .env
```

Abre `.env` y define:

```text
GEMINI_API_KEY=tu_clave_aqui
```

El archivo `.env` está en `.gitignore`: **no lo subas al repositorio**. Si la clave no está definida, el endpoint del agente responde `503`.

### Modelo del primer parcial

El agente usa el modelo guardado en `models/pipeline.joblib`. Si el archivo no existe (los `.joblib` no se versionan), se genera desde la raíz del proyecto:

```bash
python scripts/run_pipeline.py --download
```

Con `--quick` se hace una prueba rápida con menos datos. Para comprobar que el modelo cargó, abre `http://127.0.0.1:8000/api/v1/health`: debe indicar `model_loaded: true`.

## Ejecución

Se necesitan dos terminales, con el entorno virtual activado en la primera.

### Backend (puerto 8000)

```bash
cd backend
fastapi dev app/main.py
```

Documentación interactiva de la API: `http://127.0.0.1:8000/docs`.

### Frontend (puerto 5173)

```bash
cd frontend
npm run dev
```

Abre `http://localhost:5173`. Vite redirige las rutas `/api` hacia el backend, por lo que no hay que configurar CORS.

### Vistas de la aplicación

| Ruta | Vista |
|---|---|
| `/` | Agente: formulario con mensaje y CSV opcional, respuesta y reporte de auditoría |
| `/ejecucion` y `/ejecucion/<run_id>` | Registro de ejecución de una solicitud al agente |
| `/analisis` | Pantalla del primer parcial: preprocesamiento, predicción y métricas |

## API

Todas las rutas llevan el prefijo `/api/v1`.

| Método | Ruta | Descripción |
|---|---|---|
| GET | `/health` | Estado del servicio y del modelo |
| POST | `/predict` | Predicción de 1 a 5 estrellas |
| POST | `/preprocess` | Visualización del procesamiento NLP |
| GET | `/models/info` | Información del modelo |
| GET | `/models/metrics` | Métricas del clasificador |
| GET | `/models/experiments` | Resultados de los experimentos |
| POST | `/agent/audit` | Agente auditor (`multipart/form-data`: `mensaje` y `archivo` opcional) |
| GET | `/agent/runs/{run_id}` | Registro de ejecución de una solicitud al agente |

### Respuestas de error del agente

| Código | Causa |
|---|---|
| 413 | Archivo demasiado grande |
| 422 | Mensaje vacío o demasiado largo, archivo que no es CSV o CSV sin filas válidas |
| 502 | El modelo de lenguaje no respondió (la respuesta incluye el `run_id`) |
| 503 | Falta `GEMINI_API_KEY` |

### Ejemplo con curl

```bash
curl -X POST http://127.0.0.1:8000/api/v1/agent/audit \
  -F "mensaje=Audita este archivo" \
  -F "archivo=@resenas.csv"
```

El CSV debe tener esta forma:

```csv
review_text,rating
"El producto llegó roto",1
"Excelente calidad",5
```

## Pruebas

Pruebas del primer parcial (NLP y modelo), desde la raíz:

```bash
python -m pytest
```

Pruebas del backend y del agente, desde `backend/`:

```bash
cd backend
python -m pytest
```

Las pruebas del agente no llaman a Gemini: usan un modelo de lenguaje simulado.

## Primer parcial: pipeline y modelo

- **NLP:** normalización, tokenización, eliminación de stop words conservando negaciones, stemming, lematización y n-gramas.
- **Vectorización:** TF-IDF.
- **Modelo:** regresión logística multiclase, comparada con un modelo base mediante accuracy, precision, recall, macro F1, MAE y matriz de confusión.
- **Dataset:** reseñas de productos en español con las columnas `review_text` y `rating` (1 a 5).

## Equipo y contribuciones

Las contribuciones están en `CONTRIBUCIONES.md` y deben coincidir con el historial de commits.

## Uso de asistentes de inteligencia artificial

Durante el desarrollo del segundo parcial se utilizaron asistentes de IA (Claude y GitHub Copilot) como apoyo para la depuración, la redacción de documentación y la generación de parte del código del frontend. El autor revisó, probó y puede explicar cada aporte.