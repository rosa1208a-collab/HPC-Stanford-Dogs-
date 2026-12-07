import csv
import statistics
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

BASE = Path("examen/pame/azure/analisis")
GRAFICAS = BASE / "graficas"

ARCHIVOS = {
    "Kind": Path("examen/experimentos/tiempos-kind-16tareas.csv"),
    "Azure": Path("examen/pame/azure/resultados/tiempos-azure-16tareas.csv"),
}

def cargar_datos(ruta):
    with ruta.open(newline="", encoding="utf-8") as archivo:
        filas = list(csv.DictReader(archivo))

    datos = {}
    for fila in filas:
        if fila["exito"].lower() != "true":
            continue

        clave = (fila["estrategia"], int(fila["paralelismo"]))
        datos.setdefault(clave, []).append(float(fila["tiempo_s"]))

    return datos

datos = {nombre: cargar_datos(ruta) for nombre, ruta in ARCHIVOS.items()}

# Verificar que existan las 8 configuraciones y 3 repeticiones exitosas.
configuraciones = [
    (estrategia, p)
    for estrategia in ("block", "lpt")
    for p in (1, 2, 4, 8)
]

for entorno, registros in datos.items():
    if len(registros) != 8:
        raise ValueError(f"{entorno}: no tiene las 8 configuraciones esperadas.")

    for clave in configuraciones:
        if len(registros.get(clave, [])) != 3:
            raise ValueError(
                f"{entorno}: {clave} no tiene exactamente 3 repeticiones exitosas."
            )

resumen = {}

for entorno, registros in datos.items():
    resumen[entorno] = {}

    for estrategia, p in configuraciones:
        tiempos = registros[(estrategia, p)]
        promedio = statistics.mean(tiempos)
        desviacion = statistics.stdev(tiempos)

        resumen[entorno][(estrategia, p)] = {
            "promedio": promedio,
            "desviacion": desviacion,
        }

    for estrategia in ("block", "lpt"):
        base = resumen[entorno][(estrategia, 1)]["promedio"]

        for p in (1, 2, 4, 8):
            promedio = resumen[entorno][(estrategia, p)]["promedio"]
            speedup = base / promedio
            eficiencia = speedup / p * 100

            resumen[entorno][(estrategia, p)]["speedup"] = speedup
            resumen[entorno][(estrategia, p)]["eficiencia"] = eficiencia

# Crear CSV comparativo.
salida_csv = BASE / "comparacion_kind_azure.csv"

with salida_csv.open("w", newline="", encoding="utf-8") as archivo:
    campos = [
        "entorno", "estrategia", "paralelismo",
        "promedio_s", "desviacion_s", "speedup", "eficiencia_pct"
    ]
    escritor = csv.DictWriter(archivo, fieldnames=campos)
    escritor.writeheader()

    for entorno in ("Kind", "Azure"):
        for estrategia, p in configuraciones:
            r = resumen[entorno][(estrategia, p)]
            escritor.writerow({
                "entorno": entorno,
                "estrategia": estrategia,
                "paralelismo": p,
                "promedio_s": round(r["promedio"], 2),
                "desviacion_s": round(r["desviacion"], 2),
                "speedup": round(r["speedup"], 3),
                "eficiencia_pct": round(r["eficiencia"], 2),
            })

# Mostrar tabla en terminal.
print("\nCOMPARACIÓN KIND VS AZURE")
print("-" * 95)
print(f"{'Entorno':<10} {'Estrategia':<12} {'P':<5} {'Promedio (s)':<15} {'Speedup':<12} {'Eficiencia':<12}")

for entorno in ("Kind", "Azure"):
    for estrategia, p in configuraciones:
        r = resumen[entorno][(estrategia, p)]
        print(
            f"{entorno:<10} {estrategia:<12} {p:<5} "
            f"{r['promedio']:<15.2f} {r['speedup']:<12.3f} "
            f"{r['eficiencia']:.2f}%"
        )

# Gráfica 1: comparación de tiempos promedio.
etiquetas = [f"{e}-{p}" for e, p in configuraciones]
kind_tiempos = [
    resumen["Kind"][c]["promedio"] for c in configuraciones
]
azure_tiempos = [
    resumen["Azure"][c]["promedio"] for c in configuraciones
]

x = list(range(len(etiquetas)))
ancho = 0.38

plt.figure(figsize=(12, 6))
plt.bar([i - ancho/2 for i in x], kind_tiempos, ancho, label="Kind")
plt.bar([i + ancho/2 for i in x], azure_tiempos, ancho, label="Azure")
plt.xticks(x, etiquetas, rotation=45)
plt.ylabel("Tiempo promedio (segundos)")
plt.xlabel("Estrategia y paralelismo")
plt.title("Comparación de tiempos promedio: Kind vs Azure")
plt.legend()
plt.tight_layout()
plt.savefig(GRAFICAS / "comparacion_kind_azure.png", dpi=150)
plt.close()

# Gráfica 2: comparación de speedup.
for estrategia in ("block", "lpt"):
    plt.figure(figsize=(8, 5))

    for entorno in ("Kind", "Azure"):
        valores = [
            resumen[entorno][(estrategia, p)]["speedup"]
            for p in (1, 2, 4, 8)
        ]
        plt.plot((1, 2, 4, 8), valores, marker="o", label=entorno)

    plt.xlabel("Paralelismo")
    plt.ylabel("Speedup")
    plt.title(f"Speedup de {estrategia}: Kind vs Azure")
    plt.xticks((1, 2, 4, 8))
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    plt.savefig(GRAFICAS / f"speedup_{estrategia}_kind_azure.png", dpi=150)
    plt.close()

# Gráfica 3: comparación de eficiencia.
for estrategia in ("block", "lpt"):
    plt.figure(figsize=(8, 5))

    for entorno in ("Kind", "Azure"):
        valores = [
            resumen[entorno][(estrategia, p)]["eficiencia"]
            for p in (1, 2, 4, 8)
        ]
        plt.plot((1, 2, 4, 8), valores, marker="o", label=entorno)

    plt.xlabel("Paralelismo")
    plt.ylabel("Eficiencia (%)")
    plt.title(f"Eficiencia de {estrategia}: Kind vs Azure")
    plt.xticks((1, 2, 4, 8))
    plt.grid(True)
    plt.legend()
    plt.tight_layout()
    plt.savefig(GRAFICAS / f"eficiencia_{estrategia}_kind_azure.png", dpi=150)
    plt.close()

print("\nArchivos generados:")
print(salida_csv)
for archivo in sorted(GRAFICAS.glob("*kind_azure.png")):
    print(archivo)
