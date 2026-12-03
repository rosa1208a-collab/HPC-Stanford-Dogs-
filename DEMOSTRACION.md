# Guion de demostración (5 minutos)

Requisitos antes de presentar:

- Kind activo como `stanford-dogs`, con un control-plane y tres workers.
- Imagen `bordes:1.0` y `bordes:1.1` cargadas en el clúster.
- 400 imágenes preparadas en `datos/entrada/prueba400`.
- Job de demostración y salidas disponibles.
- Corridas experimentales de 16 tareas completadas y gráficas regeneradas.

## 0:00–0:45 · Problema y procesamiento

Explicar que Stanford Dogs contiene fotos de tamaños distintos. Mostrar
`worker.py`: cada índice obtiene sus imágenes y aplica escala de grises,
desenfoque gaussiano, Sobel y umbral. Mostrar brevemente el reporte de tamaños
en `datos/dataset_report.json`.

## 0:45–1:30 · Clúster

```bash
kubectl get nodes -o wide
```

Señalar el control-plane y los tres workers. Explicar que la carpeta `datos/`
del equipo está montada como `/data` en los workers mediante la configuración
generada por `scripts/generar-kind-config.sh`.

## 1:30–2:30 · Job indexado y distribución

```bash
kubectl get job bordes-prueba
kubectl get pods -l app=bordes-prueba -o wide
```

Mostrar que el Job usa `completionMode: Indexed`, 8 completions y paralelismo
4. Señalar los nodos donde corrieron los pods.

## 2:30–3:15 · Resultados visuales

Abrir `datos/salida/prueba400/mosaico.png` y explicar que `merge.py` combina
las partes CSV/JSON y construye el mosaico de bordes.

## 3:15–4:15 · Experimentos y análisis

Mostrar `tiempos.csv` y las gráficas de `analisis/`. Comparar las estrategias
`block`, `cyclic` y `lpt`, e indicar que el análisis usa las mediciones de 16
tareas y paralelismos 1, 2, 4 y 8.

## 4:15–5:00 · Tolerancia a fallos y cierre

Mostrar `evidencias/fallo_pods.txt` y `evidencias/fallo_job.yaml`: el índice
falló en el primer intento y Kubernetes creó un pod de reintento que completó
el índice. Cerrar resumiendo speedup, eficiencia y desbalance observados.

Si una corrida en vivo tarda demasiado, usar las evidencias guardadas y no
presentarlas como una ejecución en vivo.
