import csv
import statistics
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

BASE = Path("examen/pame/azure")
ARCHIVO = BASE / "resultados/tiempos-azure-16tareas.csv"
SALIDA = BASE / "analisis"
GRAFICAS = SALIDA / "graficas"

GRAFICAS.mkdir(parents=True, exist_ok=True)

with ARCHIVO.open(newline="", encoding="utf-8") as f:
    filas = list(csv.DictReader(f))

filas = [r for r in filas if r["exito"].lower() == "true"]

if len(filas) != 24:
    raise SystemExit(
        f"Se esperaban 24 experimentos exitosos y hay {len(filas)}."
    )

resumen = {}

for estrategia in ("block", "lpt"):
    tiempos_base = [
        float(r["tiempo_s"])
        for r in filas
        if r["estrategia"] == estrategia
        and int(r["paralelismo"]) == 1
    ]

    promedio_base = statistics.mean(tiempos_base)

    for p in (1, 2, 4, 8):
        tiempos = [
            float(r["tiempo_s"])
            for r in filas
            if r["estrategia"] == estrategia
            and int(r["paralelismo"]) == p
        ]

        promedio = statistics.mean(tiempos)
        desviacion = statistics.stdev(tiempos)
        speedup = promedio_base / promedio
        eficiencia = speedup / p * 100

        resumen[(estrategia, p)] = {
            "promedio": promedio,
            "desviacion": desviacion,
            "speedup": speedup,
            "eficiencia": eficiencia
        }

# Guardar tabla de análisis
archivo_salida = SALIDA / "resumen_azure.csv"

with archivo_salida.open("w", newline="", encoding="utf-8") as f:
    campos = [
        "estrategia", "paralelismo", "promedio_s",
        "desviacion_s", "speedup", "eficiencia_porcentaje"
    ]
    escritor = csv.DictWriter(f, fieldnames=campos)
    escritor.writeheader()

    for (estrategia, p), datos in resumen.items():
        escritor.writerow({
            "estrategia": estrategia,
            "paralelismo": p,
            "promedio_s": round(datos["promedio"], 2),
            "desviacion_s": round(datos["desviacion"], 2),
            "speedup": round(datos["speedup"], 3),
            "eficiencia_porcentaje": round(datos["eficiencia"], 2)
        })

# Imprimir tabla
print("\nRESULTADOS DE AZURE")
print("-" * 85)
print(
    f"{'Estrategia':<12}{'P':<6}{'Promedio':<14}"
    f"{'Desv.':<12}{'Speedup':<12}{'Eficiencia':<12}"
)

for (estrategia, p), datos in resumen.items():
    print(
        f"{estrategia:<12}{p:<6}"
        f"{datos['promedio']:<14.2f}"
        f"{datos['desviacion']:<12.2f}"
        f"{datos['speedup']:<12.3f}"
        f"{datos['eficiencia']:<12.2f}%"
    )

# Gráfica de tiempos
for estrategia in ("block", "lpt"):
    valores = [
        resumen[(estrategia, p)]["promedio"]
        for p in (1, 2, 4, 8)
    ]

    plt.figure()
    plt.plot([1, 2, 4, 8], valores, marker="o")
    plt.title(f"Tiempo promedio - {estrategia.upper()} en Azure")
    plt.xlabel("Paralelismo")
    plt.ylabel("Tiempo promedio (segundos)")
    plt.xticks([1, 2, 4, 8])
    plt.grid(True)
    plt.savefig(GRAFICAS / f"tiempos_{estrategia}.png", dpi=150)
    plt.close()

# Comparación de estrategias
plt.figure()

for estrategia in ("block", "lpt"):
    valores = [
        resumen[(estrategia, p)]["promedio"]
        for p in (1, 2, 4, 8)
    ]
    plt.plot([1, 2, 4, 8], valores, marker="o", label=estrategia.upper())

plt.title("Comparación de tiempos: Block vs LPT en Azure")
plt.xlabel("Paralelismo")
plt.ylabel("Tiempo promedio (segundos)")
plt.xticks([1, 2, 4, 8])
plt.legend()
plt.grid(True)
plt.savefig(GRAFICAS / "comparacion_block_lpt.png", dpi=150)
plt.close()

# Gráfica de speedup
plt.figure()

for estrategia in ("block", "lpt"):
    valores = [
        resumen[(estrategia, p)]["speedup"]
        for p in (1, 2, 4, 8)
    ]
    plt.plot([1, 2, 4, 8], valores, marker="o", label=estrategia.upper())

plt.title("Speedup de las estrategias en Azure")
plt.xlabel("Paralelismo")
plt.ylabel("Speedup")
plt.xticks([1, 2, 4, 8])
plt.legend()
plt.grid(True)
plt.savefig(GRAFICAS / "speedup_azure.png", dpi=150)
plt.close()

print("\nArchivos generados:")
print(archivo_salida)
print(GRAFICAS)
