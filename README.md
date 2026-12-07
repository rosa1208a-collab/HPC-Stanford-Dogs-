# Stanford Dogs: procesamiento de bordes

Proyecto independiente de LabTrack para la Fase 1 del trabajo. Descarga una
muestra reproducible de 5,000 imágenes del dataset Stanford Dogs, procesa cada
imagen y combina los resultados con un mosaico.

El dataset completo se obtiene del [sitio de Stanford Dogs](https://vision.stanford.edu/aditya86/ImageNetDogs/).
La descarga se transmite directamente al extractor; solo se conservan las
5,000 imágenes de la muestra. Los datos no se incluyen en Git.

## Requisitos

- Python 3.10 o superior
- Docker Engine 24 o superior para construir la imagen
- Conexión a Internet y espacio libre para las imágenes seleccionadas y sus
  resultados

## Preparar el dataset

Desde la raíz de este proyecto:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
python download_dataset.py
```

El script hace una selección aleatoria reproducible con semilla `1208` y guarda
las imágenes en `datos/entrada/stanforddogs/`. Genera `datos/dataset.env` y
`datos/dataset_report.json`, con el número de fotos, sus tamaños y dimensiones.
No sobrescribe una descarga que ya exista.

## Procesamiento local con cuatro índices

Cada worker lista el mismo conjunto de imágenes y procesa un bloque
determinista. El pipeline es escala de grises, desenfoque gaussiano, Sobel y
umbral.

```bash
for index in 0 1 2 3; do
  python worker.py \
    --index "$index" \
    --total-tasks 4 \
    --input-dir datos/entrada/stanforddogs \
    --output-dir datos/salida/demo
done

python merge.py --results-dir datos/salida/demo --expected-tasks 4
```

El worker escribe `part-XXXX.csv` y `part-XXXX.json`; el merge produce
`resultados.csv`, `summary.json` y un `mosaico.png` de hasta 25 resultados.
Los errores de lectura de una imagen quedan anotados en el CSV y no detienen el
procesamiento de las demás.

## Construir y probar Docker

```bash
docker build -t bordes:1.0 .
docker run --rm \
  -e JOB_COMPLETION_INDEX=0 \
  -e TOTAL_TASKS=4 \
  -v "$PWD/datos:/data" \
  bordes:1.0
```

Para el clúster, monta el volumen compartido en `/data`; los valores de índice
y número de tareas pueden llegar mediante `JOB_COMPLETION_INDEX` y
`TOTAL_TASKS`. La imagen procesa el bloque asignado y guarda la parte
correspondiente en `/data/salida/demo`.

## GitHub

El repositorio contiene el código y el reporte de tamaños, no las fotografías.
`datos/entrada/` y `datos/salida/` están excluidos de Git; al clonar el
proyecto, ejecuta `python download_dataset.py` para descargar la muestra.

## Fase 2: Kind e Indexed Job

Requisitos: Docker, `kind` y `kubectl`. Descarga el dataset y, desde la raíz
del repositorio, genera la configuración con la ruta de datos de este equipo:

```bash
bash scripts/generar-kind-config.sh
kind create cluster --name stanford-dogs --config kind-config.local.yaml
docker build -t bordes:1.0 -t bordes:1.1 .
kind load docker-image bordes:1.0 bordes:1.1 --name stanford-dogs
```

Prepara las 400 imágenes de demostración y ejecuta el Job (8 índices, 4 en
paralelo):

```bash
mkdir -p datos/entrada/prueba400
python -c 'from pathlib import Path; import shutil; src=sorted(Path("datos/entrada/stanforddogs").glob("*.jpg"))[:400]; dst=Path("datos/entrada/prueba400"); [shutil.copy2(p, dst/p.name) for p in src]; assert len(src) == 400'
kubectl apply -f job.yaml
kubectl wait --for=condition=complete job/bordes-prueba --timeout=1800s
kubectl get pods -l app=bordes-prueba -o wide
python merge.py --results-dir datos/salida/prueba400 --expected-tasks 8
```

## Fase 3: estrategias, experimentos y reintentos

La rama de experimentos usa la imagen `bordes:1.1`, las estrategias `block`,
`cyclic` y `lpt`, paralelismos 1/2/4/8 y 3 repeticiones. La configuración
actual fija 16 tareas por experimento. Con el clúster activo, la imagen cargada
y el dataset accesible en los nodos:

```bash
python experimentos.py correr
python experimentos.py fallo
```

Antes de ejecutar, los comandos verifican el contexto `kind-stanford-dogs`, que
los nodos estén listos y que existan las 5,000 imágenes. Si Kubernetes no puede
crear o consultar un Job, el runner se detiene y no registra ese fallo de
conexión como una medición experimental.

`tiempos.csv` conserva las 36 mediciones anteriores con `tareas=8`; las
nuevas corridas registran `tareas=16` y no se confunden con aquellas.

## Fase 4: métricas y gráficas

Después de completar las 36 corridas de 16 tareas:

```bash
python -m pip install pandas matplotlib
python analisis.py
```

El análisis genera la tabla de speedup, eficiencia, fracción serial y
desbalance, además de las gráficas en `analisis/`. No presentes las gráficas
históricas de 8 tareas como resultados de la configuración de 16 tareas.

## Demostración

Usa el [guion de cinco minutos](DEMOSTRACION.md) después de regenerar los
resultados de 16 tareas y las gráficas.
La [presentación visual](presentacion.html) se puede abrir en un navegador; el
[reporte técnico](reporte-tecnico.pdf) resume las mediciones disponibles e
indica claramente que corresponden a 8 tareas.
