#!/usr/bin/env python3
"""
Parte 3 (Angel): experimentos con las estrategias block / cyclic / lpt.

Uso (desde la raiz del repo):
  python experimentos.py correr    # las 36 pruebas -> tiempos.csv
  python experimentos.py fallo     # prueba de tolerancia a fallos
"""
import csv, os, shutil, subprocess, sys, time

# ---------- Configuracion (ajusta a lo de Pamela) ----------
IMAGEN = "bordes:1.1"
NUM_TAREAS = 16
ESTRATEGIAS = ["block", "cyclic", "lpt"]
PARALELISMOS = [1, 2, 4, 8]
REPETICIONES = 3                      # 3 x 4 x 3 = 36 pruebas
CSV_SALIDA = "tiempos.csv"
CSV_CAMPOS = ["estrategia", "paralelismo", "repeticion", "tiempo_s", "exito", "tareas"]
EVIDENCIAS = "evidencias"
TIMEOUT = "1800s"
MOUNT_PATH = "/data"
DATA_DIR = "/data/entrada/stanforddogs"
SALIDA_LOCAL = "datos/salida"         # misma carpeta vista desde tu compu
SALIDA_POD = "/data/salida"
HOST_PATH = "/data"

PLANTILLA = """\
apiVersion: batch/v1
kind: Job
metadata:
  name: {nombre}
spec:
  completionMode: Indexed
  completions: {completions}
  parallelism: {paralelismo}
  backoffLimitPerIndex: 3
  maxFailedIndexes: 2
  template:
    spec:
      restartPolicy: Never
      securityContext:
        runAsUser: 1000
        runAsGroup: 1000
      containers:
      - name: worker
        image: {imagen}
        imagePullPolicy: IfNotPresent
        env:
        - name: TOTAL_TASKS
          value: "{completions}"
        - name: ESTRATEGIA
          value: "{estrategia}"
        - name: FALLO_INDICE
          value: "{fallo}"
        - name: DATA_DIR
          value: "{data_dir}"
        - name: OUTPUT_DIR
          value: "{salida_pod}/{nombre}"
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        resources:
          requests: {{cpu: "250m", memory: "256Mi"}}
          limits: {{cpu: "500m", memory: "512Mi"}}
        volumeMounts:
        - name: datos
          mountPath: {mount}
      volumes:
      - name: datos
        hostPath:
          path: {host_path}
"""


def sh(cmd):
    return subprocess.run(cmd, shell=True, text=True, capture_output=True)


def correr_job(estrategia, paralelismo, rep, fallo=-1):
    nombre = "bordes-fallo" if fallo >= 0 else f"bordes-{estrategia}-p{paralelismo}-r{rep}"
    yaml_txt = PLANTILLA.format(
        nombre=nombre, completions=NUM_TAREAS, paralelismo=paralelismo,
        imagen=IMAGEN, estrategia=estrategia, fallo=fallo, data_dir=DATA_DIR,
        salida_pod=SALIDA_POD, mount=MOUNT_PATH, host_path=HOST_PATH)
    os.makedirs(EVIDENCIAS, exist_ok=True)
    ruta_yaml = os.path.join(EVIDENCIAS, f"{nombre}.yaml")
    with open(ruta_yaml, "w") as f:
        f.write(yaml_txt)

    # limpiar corrida anterior (job y carpeta de salida)
    sh(f"kubectl delete job {nombre} --ignore-not-found")
    shutil.rmtree(os.path.join(SALIDA_LOCAL, nombre), ignore_errors=True)

    t0 = time.perf_counter()
    sh(f"kubectl apply -f {ruta_yaml}")
    r = sh(f"kubectl wait --for=condition=complete job/{nombre} --timeout={TIMEOUT}")
    seg = time.perf_counter() - t0
    ok = r.returncode == 0

    # evidencias
    sh(f"kubectl get pods -l job-name={nombre} -o wide > {EVIDENCIAS}/{nombre}_pods.txt")
    sh(f"kubectl describe job {nombre} > {EVIDENCIAS}/{nombre}_describe.txt")
    # guardar solo los part-*.csv/json (para el desbalance) y borrar los PNG
    salida = os.path.join(SALIDA_LOCAL, nombre)
    destino = os.path.join(EVIDENCIAS, "partes", nombre)
    os.makedirs(destino, exist_ok=True)
    for archivo in os.listdir(salida) if os.path.isdir(salida) else []:
        if archivo.startswith("part-"):
            shutil.copy(os.path.join(salida, archivo), destino)
    shutil.rmtree(os.path.join(salida, "edges"), ignore_errors=True)
    return seg, ok, nombre


def correr_experimentos():
    nuevo = not os.path.exists(CSV_SALIDA)
    hechos = set()
    if not nuevo:
        with open(CSV_SALIDA) as g:
            reader = csv.DictReader(g)
            if not set(CSV_CAMPOS).issubset(reader.fieldnames or []):
                raise ValueError(
                    f"{CSV_SALIDA} no incluye la columna 'tareas'. "
                    "Conserva el archivo histórico y prepara uno compatible antes de continuar."
                )
            for r in reader:
                if r["exito"] == "True" and int(r["tareas"]) == NUM_TAREAS:
                    hechos.add((r["estrategia"], r["paralelismo"], r["repeticion"]))
    with open(CSV_SALIDA, "a", newline="") as f:
        w = csv.writer(f)
        if nuevo:
            w.writerow(CSV_CAMPOS)
        n = 0
        for est in ESTRATEGIAS:
            for p in PARALELISMOS:
                for rep in range(1, REPETICIONES + 1):
                    n += 1
                    if (est, str(p), str(rep)) in hechos:
                        print(f"[{n}/36] {est} p{p} r{rep}: ya estaba, se salta")
                        continue
                    seg, ok, nombre = correr_job(est, p, rep)
                    w.writerow([est, p, rep, f"{seg:.2f}", ok, NUM_TAREAS])
                    f.flush()
                    print(f"[{n}/36] {nombre}: {seg:.1f}s ok={ok}")
                    sh(f"kubectl delete job {nombre} --ignore-not-found")


def prueba_fallo(indice=3):
    """El worker del indice FALLO_INDICE truena la primera vez y Kubernetes lo reintenta."""
    seg, ok, nombre = correr_job("block", 4, 1, fallo=indice)
    print(f"Job con fallo en indice {indice}: {seg:.1f}s, termino bien={ok}")
    sh(f"kubectl get pods -l job-name={nombre} -o wide > {EVIDENCIAS}/fallo_pods.txt")
    sh(f"kubectl get job {nombre} -o yaml > {EVIDENCIAS}/fallo_job.yaml")
    print("Revisa evidencias/fallo_pods.txt: un pod Error y otro Completed para ese indice.")


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else ""
    if accion == "correr":
        correr_experimentos()
    elif accion == "fallo":
        prueba_fallo()
    else:
        print(__doc__)