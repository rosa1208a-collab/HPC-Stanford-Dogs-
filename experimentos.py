#!/usr/bin/env python3
"""
Parte 3 (Angel): experimentos con las estrategias block / cyclic / lpt.

Uso (desde la raiz del repo):
  python experimentos.py correr    # las 36 pruebas -> tiempos.csv
  python experimentos.py fallo     # prueba de tolerancia a fallos
"""
import csv, os, shutil, subprocess, sys, time
from pathlib import Path

# ---------- Configuracion (ajusta a lo de Pamela) ----------
IMAGEN = "bordes:1.1"
NUM_TAREAS = 16
ESTRATEGIAS = ["block", "lpt"]
PARALELISMOS = [1, 2, 4, 8]
REPETICIONES = 3                      # 2 x 4 x 3 = 24 pruebas
CSV_SALIDA = "tiempos.csv"
CSV_CAMPOS = ["estrategia", "paralelismo", "repeticion", "tiempo_s", "exito", "tareas"]
EVIDENCIAS = "evidencias"
TIMEOUT = "1800s"
MOUNT_PATH = "/data"
DATA_DIR = "/data/entrada/stanforddogs"
SALIDA_LOCAL = "datos/salida"         # misma carpeta vista desde tu compu
SALIDA_POD = "/data/salida"
HOST_PATH = "/data"
CONTEXTO_ESPERADO = "kind-stanford-dogs"
DATASET_LOCAL = Path("datos/entrada/stanforddogs")
EXTENSIONES_IMAGEN = {".jpg", ".jpeg", ".png"}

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


def comprobar_precondiciones():
    if shutil.which("kubectl") is None:
        raise RuntimeError("No se encontró kubectl en PATH.")

    contexto = sh("kubectl config current-context")
    if contexto.returncode != 0:
        detalle = (contexto.stderr or contexto.stdout).strip()
        raise RuntimeError(f"No se pudo consultar el contexto de kubectl: {detalle}")
    contexto_actual = contexto.stdout.strip()
    if contexto_actual != CONTEXTO_ESPERADO:
        raise RuntimeError(
            f"Contexto activo: {contexto_actual or '(ninguno)'}. "
            f"Activa {CONTEXTO_ESPERADO} antes de ejecutar los experimentos."
        )

    nodos = sh("kubectl get nodes --no-headers --request-timeout=5s")
    if nodos.returncode != 0:
        detalle = (nodos.stderr or nodos.stdout).strip()
        raise RuntimeError(f"No se puede contactar el clúster Kubernetes: {detalle}")
    if not nodos.stdout.strip():
        raise RuntimeError("El clúster Kubernetes no reporta nodos.")

    listos = sh("kubectl wait --for=condition=Ready nodes --all --timeout=10s")
    if listos.returncode != 0:
        detalle = (listos.stderr or listos.stdout).strip()
        raise RuntimeError(f"Hay nodos de Kubernetes que no están Ready: {detalle}")

    if not DATASET_LOCAL.is_dir():
        raise RuntimeError(f"No existe el dataset local: {DATASET_LOCAL}")
    cantidad = sum(
        1
        for ruta in DATASET_LOCAL.rglob("*")
        if ruta.is_file() and ruta.suffix.lower() in EXTENSIONES_IMAGEN
    )
    if cantidad != 5000:
        raise RuntimeError(
            f"Se requieren las 5000 imágenes del dataset; se encontraron {cantidad} "
            f"en {DATASET_LOCAL}."
        )


def exigir_exito(resultado, accion):
    if resultado.returncode != 0:
        detalle = (resultado.stderr or resultado.stdout).strip()
        raise RuntimeError(f"{accion} falló: {detalle}")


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
    exigir_exito(
        sh(f"kubectl delete job {nombre} --ignore-not-found"),
        f"Eliminar Job anterior {nombre}",
    )
    shutil.rmtree(os.path.join(SALIDA_LOCAL, nombre), ignore_errors=True)

    t0 = time.perf_counter()
    exigir_exito(sh(f"kubectl apply -f {ruta_yaml}"), f"Crear Job {nombre}")
    r = sh(f"kubectl wait --for=condition=complete job/{nombre} --timeout={TIMEOUT}")
    seg = time.perf_counter() - t0
    ok = r.returncode == 0

    if not ok:
        exigir_exito(
            sh(f"kubectl get job {nombre} -o name --request-timeout=5s"),
            f"Consultar Job {nombre} después de fallar la espera",
        )

    # evidencias
    pods = sh(f"kubectl get pods -l job-name={nombre} -o wide")
    exigir_exito(pods, f"Guardar pods del Job {nombre}")
    with open(f"{EVIDENCIAS}/{nombre}_pods.txt", "w") as f:
        f.write(pods.stdout)
    descripcion = sh(f"kubectl describe job {nombre}")
    exigir_exito(descripcion, f"Guardar descripción del Job {nombre}")
    with open(f"{EVIDENCIAS}/{nombre}_describe.txt", "w") as f:
        f.write(descripcion.stdout)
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
    comprobar_precondiciones()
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
    comprobar_precondiciones()
    seg, ok, nombre = correr_job("block", 4, 1, fallo=indice)
    print(f"Job con fallo en indice {indice}: {seg:.1f}s, termino bien={ok}")
    pods = sh(f"kubectl get pods -l job-name={nombre} -o wide")
    exigir_exito(pods, f"Guardar pods del Job de fallo {nombre}")
    Path(EVIDENCIAS, "fallo_pods.txt").write_text(pods.stdout, encoding="utf-8")
    job = sh(f"kubectl get job {nombre} -o yaml")
    exigir_exito(job, f"Guardar YAML del Job de fallo {nombre}")
    Path(EVIDENCIAS, "fallo_job.yaml").write_text(job.stdout, encoding="utf-8")
    print("Revisa evidencias/fallo_pods.txt: un pod Error y otro Completed para ese indice.")


if __name__ == "__main__":
    accion = sys.argv[1] if len(sys.argv) > 1 else ""
    try:
        if accion == "correr":
            correr_experimentos()
        elif accion == "fallo":
            prueba_fallo()
        else:
            print(__doc__)
    except RuntimeError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(1) from exc
