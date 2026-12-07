#!/usr/bin/env python3

import csv
import os
import subprocess
import time
import tarfile
from pathlib import Path

# CONFIGURACION DE AZURE
IP_LIDER = "130.131.42.40"
USUARIO = "azureuser"
LLAVE = str(Path.home() / ".ssh/azure_hpc")

IMAGEN = "bordes:1.1"
NUM_TAREAS = 16
ESTRATEGIAS = ["block", "lpt"]
PARALELISMOS = [1, 2, 4, 8]
REPETICIONES = 3

DATA_DIR = "/data/entrada/stanforddogs"
OUTPUT_DIR = "/data/salida"
NFS_OUTPUT_DIR = "/srv/datos/salida"
PVC = "pvc-nfs-examen"

BASE = Path("examen/pame/azure")
MANIFIESTOS = BASE / "manifiestos"
EVIDENCIAS = BASE / "evidencias"
RESULTADOS = BASE / "resultados"
PARTES = RESULTADOS / "partes"

CSV_SALIDA = RESULTADOS / "tiempos-azure-16tareas.csv"

CAMPOS = [
    "estrategia",
    "paralelismo",
    "repeticion",
    "tiempo_s",
    "exito",
    "tareas"
]

TIMEOUT = "1800s"


def ejecutar(comando):
    return subprocess.run(
        comando,
        text=True,
        capture_output=True
    )


def ssh(comando):
    comando_remoto = (
        "export KUBECONFIG=/home/azureuser/.kube/config; "
        + comando
    )

    return ejecutar([
        "ssh",
        "-o", "IdentitiesOnly=yes",
        "-i", LLAVE,
        f"{USUARIO}@{IP_LIDER}",
        comando_remoto
    ])


def copiar_a_azure(local, remoto):
    return ejecutar([
        "scp",
        "-o", "IdentitiesOnly=yes",
        "-i", LLAVE,
        str(local),
        f"{USUARIO}@{IP_LIDER}:{remoto}"
    ])


def copiar_de_azure(remoto, local):
    return ejecutar([
        "scp",
        "-o", "IdentitiesOnly=yes",
        "-i", LLAVE,
        f"{USUARIO}@{IP_LIDER}:{remoto}",
        str(local)
    ])


def crear_yaml(nombre, estrategia, paralelismo):

    contenido = f"""\
apiVersion: batch/v1
kind: Job
metadata:
  name: {nombre}
spec:
  completionMode: Indexed
  completions: {NUM_TAREAS}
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
        image: {IMAGEN}
        imagePullPolicy: IfNotPresent
        env:
        - name: TOTAL_TASKS
          value: "{NUM_TAREAS}"
        - name: ESTRATEGIA
          value: "{estrategia}"
        - name: FALLO_INDICE
          value: "-1"
        - name: DATA_DIR
          value: "{DATA_DIR}"
        - name: OUTPUT_DIR
          value: "{OUTPUT_DIR}/{nombre}"
        - name: NODE_NAME
          valueFrom:
            fieldRef:
              fieldPath: spec.nodeName
        resources:
          requests:
            cpu: "250m"
            memory: "256Mi"
          limits:
            cpu: "500m"
            memory: "512Mi"
        volumeMounts:
        - name: datos
          mountPath: /data
      volumes:
      - name: datos
        persistentVolumeClaim:
          claimName: {PVC}
"""

    MANIFIESTOS.mkdir(parents=True, exist_ok=True)

    ruta = MANIFIESTOS / f"{nombre}.yaml"
    ruta.write_text(contenido)

    return ruta


def guardar_evidencias(nombre):
    carpeta = EVIDENCIAS / nombre
    carpeta.mkdir(parents=True, exist_ok=True)

    comandos = {
        "pods.txt": f"kubectl get pods -l job-name={nombre} -o wide",
        "job.txt": f"kubectl describe job {nombre}",
        "logs.txt": f"kubectl logs -l job-name={nombre} --all-containers=true"
    }

    for archivo, comando in comandos.items():
        resultado = ssh(comando)
        (carpeta / archivo).write_text(
            resultado.stdout + resultado.stderr
        )

    # Empaquetar los CSV y JSON de las tareas desde NFS
    remoto_tar = f"/tmp/{nombre}-partes.tar.gz"
    comando_tar = (
        f"cd {NFS_OUTPUT_DIR}/{nombre} && "
        f"tar -czf {remoto_tar} part-*.csv part-*.json"
    )

    resultado = ssh(comando_tar)
    if resultado.returncode != 0:
        raise RuntimeError(
            f"No se pudieron empaquetar los resultados de {nombre}: "
            f"{resultado.stderr}"
        )

    archivo_local = carpeta / "partes.tar.gz"

    try:
        resultado = copiar_de_azure(remoto_tar, archivo_local)
        if resultado.returncode != 0:
            raise RuntimeError(
                f"No se pudieron descargar las partes de {nombre}: "
                f"{resultado.stderr}"
            )

        destino = PARTES / nombre
        destino.mkdir(parents=True, exist_ok=True)

        with tarfile.open(archivo_local, "r:gz") as tar:
            tar.extractall(destino)

        csvs = list(destino.glob("part-*.csv"))
        jsons = list(destino.glob("part-*.json"))

        if len(csvs) != NUM_TAREAS or len(jsons) != NUM_TAREAS:
            raise RuntimeError(
                f"Resultados incompletos en {nombre}: "
                f"{len(csvs)} CSV y {len(jsons)} JSON; "
                f"se esperaban {NUM_TAREAS} de cada uno."
            )

        # Comprobar que las 16 tareas procesaron las 5000 imágenes.
        import csv

        total_imagenes = 0
        total_correctas = 0
        total_errores = 0

        for archivo_csv in csvs:
            with archivo_csv.open(
                newline="", encoding="utf-8"
            ) as f:
                filas = list(csv.DictReader(f))

            total_imagenes += len(filas)
            total_correctas += sum(
                fila["status"] == "ok" for fila in filas
            )
            total_errores += sum(
                fila["status"] != "ok" for fila in filas
            )

        if (
            total_imagenes != 5000
            or total_correctas != 5000
            or total_errores != 0
        ):
            raise RuntimeError(
                f"Procesamiento incorrecto en {nombre}: "
                f"{total_imagenes} imágenes, "
                f"{total_correctas} correctas y "
                f"{total_errores} errores."
            )

        print(
            f"Evidencias verificadas: {len(csvs)} CSV y "
            f"{len(jsons)} JSON."
        )
        print(
            f"Procesamiento correcto: {total_correctas}/5000 "
            f"imágenes, sin errores."
        )

    finally:
        archivo_local.unlink(missing_ok=True)
        ssh(f"rm -f {remoto_tar}")

    # Borrar las imágenes temporales de esta ejecución en Azure.
    # Los CSV y JSON ya quedaron guardados localmente.
    limpieza = ssh(f"rm -rf {NFS_OUTPUT_DIR}/{nombre}")
    if limpieza.returncode != 0:
        raise RuntimeError(
            f"No se pudo limpiar la salida temporal de {nombre}: "
            f"{limpieza.stderr}"
        )

    return carpeta


def correr_job(estrategia, paralelismo, repeticion):

    nombre = (
        f"bordes-{estrategia}-p{paralelismo}-r{repeticion}"
    )

    print(f"\nIniciando {nombre}")

    yaml_local = crear_yaml(
        nombre,
        estrategia,
        paralelismo
    )

    yaml_remoto = f"/home/{USUARIO}/{nombre}.yaml"

    # Limpiar ejecucion anterior
    ssh(f"kubectl delete job {nombre} --ignore-not-found")
    ssh(f"rm -rf {NFS_OUTPUT_DIR}/{nombre}")

    # Copiar manifiesto
    resultado = copiar_a_azure(
        yaml_local,
        yaml_remoto
    )

    if resultado.returncode != 0:
        print("Error al copiar YAML:", resultado.stderr)
        return 0, False

    # Aplicar Job y medir tiempo
    inicio = time.perf_counter()

    aplicar = ssh(f"kubectl apply -f {yaml_remoto}")

    if aplicar.returncode != 0:
        print("Error al aplicar Job:", aplicar.stderr)
        return 0, False

    espera = ssh(
        f"kubectl wait --for=condition=complete "
        f"job/{nombre} --timeout={TIMEOUT}"
    )

    tiempo = time.perf_counter() - inicio

    exito = espera.returncode == 0

    print(f"Tiempo: {tiempo:.2f} segundos")
    print(f"Exito: {exito}")

    # Guardar evidencias y partes
    guardar_evidencias(nombre)

    # Eliminar Job, conservar resultados descargados
    ssh(f"kubectl delete job {nombre} --ignore-not-found")
    ssh(f"rm -f {yaml_remoto}")

    return tiempo, exito


def correr_experimentos():

    MANIFIESTOS.mkdir(parents=True, exist_ok=True)
    EVIDENCIAS.mkdir(parents=True, exist_ok=True)
    PARTES.mkdir(parents=True, exist_ok=True)
    RESULTADOS.mkdir(parents=True, exist_ok=True)

    print("Verificando conexion con Azure...")

    resultado = ssh("kubectl get nodes")

    if resultado.returncode != 0:
        print("No se pudo conectar con el lider.")
        print(resultado.stderr)
        return

    print(resultado.stdout)

    resultado = ssh(f"kubectl get pvc {PVC}")

    if resultado.returncode != 0:
        print("No se encontro el PVC.")
        print(resultado.stderr)
        return

    print(resultado.stdout)

    resultado = ssh(
        "find /srv/datos/entrada/stanforddogs "
        "-type f | wc -l"
    )

    print("Archivos en dataset:", resultado.stdout.strip())

    if resultado.returncode != 0:
        print("No se pudo verificar el dataset.")
        return

    if int(resultado.stdout.strip()) != 5000:
        print("El dataset no contiene exactamente 5000 archivos.")
        return

    # Recuperar solamente las ejecuciones exitosas anteriores.
    registros_validos = []

    if CSV_SALIDA.exists():
        with CSV_SALIDA.open(
            "r", newline="", encoding="utf-8"
        ) as archivo:
            lector = csv.DictReader(archivo)

            for fila in lector:
                if fila["exito"].strip().lower() == "true":
                    registros_validos.append(fila)

    completadas = {
        (
            fila["estrategia"],
            int(fila["paralelismo"]),
            int(fila["repeticion"])
        )
        for fila in registros_validos
    }

    # Reescribir el CSV conservando las pruebas exitosas.
    with CSV_SALIDA.open(
        "w", newline="", encoding="utf-8"
    ) as archivo:
        escritor = csv.DictWriter(archivo, fieldnames=CAMPOS)
        escritor.writeheader()
        escritor.writerows(registros_validos)

    total = (
        len(ESTRATEGIAS)
        * len(PARALELISMOS)
        * REPETICIONES
    )

    print(f"\nExperimentos totales: {total}")
    print(f"Experimentos exitosos conservados: {len(completadas)}")
    print(f"Experimentos pendientes: {total - len(completadas)}")

    with CSV_SALIDA.open(
        "a", newline="", encoding="utf-8"
    ) as archivo:

        escritor = csv.writer(archivo)

        contador = len(completadas)

        for estrategia in ESTRATEGIAS:
            for paralelismo in PARALELISMOS:
                for repeticion in range(1, REPETICIONES + 1):

                    clave = (
                        estrategia,
                        paralelismo,
                        repeticion
                    )

                    if clave in completadas:
                        print(
                            f"\nOMITIDA: {estrategia}, "
                            f"paralelismo {paralelismo}, "
                            f"repeticion {repeticion} "
                            f"(ya existe un resultado exitoso)."
                        )
                        continue

                    contador += 1

                    print(
                        f"\nPRUEBA {contador}/{total}: "
                        f"{estrategia}, paralelismo "
                        f"{paralelismo}, repeticion {repeticion}"
                    )

                    tiempo, exito = correr_job(
                        estrategia,
                        paralelismo,
                        repeticion
                    )

                    escritor.writerow([
                        estrategia,
                        paralelismo,
                        repeticion,
                        f"{tiempo:.2f}",
                        exito,
                        NUM_TAREAS
                    ])

                    archivo.flush()

                    if exito:
                        completadas.add(clave)

                    print(
                        f"Finalizada. Exito: {exito}"
                    )

    print("\nPROCESO DE EXPERIMENTOS TERMINADO.")
    print("Resultados:", CSV_SALIDA)
    print("Ejecuciones exitosas:", len(completadas), "de", total)




if __name__ == "__main__":
    correr_experimentos()
