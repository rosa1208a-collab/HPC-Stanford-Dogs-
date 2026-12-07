#!/usr/bin/env python3
"""
Parte 4: analisis de resultados (speedup, eficiencia, Amdahl, desbalance, graficas).

Uso (desde la raiz del repo, con tiempos.csv y evidencias/partes/ listos):
  pip install pandas matplotlib
  python analisis.py              # tabla + graficas
  python analisis.py mosaico datos/salida/bordes-block-p4-r1/edges   # mosaico de imagenes
"""
import glob, json, os, sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

CSV = "tiempos.csv"
PARTES = "evidencias/partes"
SALIDA = "analisis"
NUM_TAREAS = 16


def tabla():
    df = pd.read_csv(CSV)
    if "tareas" not in df.columns:
        raise ValueError("tiempos.csv no indica el número de tareas por ejecución.")
    df = df[df["exito"].astype(str) == "True"]
    df = df[df["tareas"] == NUM_TAREAS]
    if df.empty:
        raise ValueError(
            f"No hay ejecuciones exitosas con {NUM_TAREAS} tareas en {CSV}; "
            "corre primero python experimentos.py correr."
        )
    # promedio de las repeticiones
    m = df.groupby(["estrategia", "paralelismo"])["tiempo_s"].agg(["mean", "std"]).reset_index()
    m = m.rename(columns={"mean": "tiempo_prom_s", "std": "desv_s"})
    filas = []
    for est, g in m.groupby("estrategia"):
        t1 = g.loc[g["paralelismo"] == 1, "tiempo_prom_s"].iloc[0]
        for _, r in g.iterrows():
            p = r["paralelismo"]
            s = t1 / r["tiempo_prom_s"]
            e = s / p
            # fraccion serial (Karp-Flatt, derivada de Amdahl): f = (1/S - 1/p) / (1 - 1/p)
            f = (1 / s - 1 / p) / (1 - 1 / p) if p > 1 else float("nan")
            filas.append({**r.to_dict(), "speedup": s, "eficiencia": e, "fraccion_serial": f})
    out = pd.DataFrame(filas)
    # speedup maximo teorico de Amdahl con la f de cada fila (p>1)
    out["amdahl_max_1/f"] = 1 / out["fraccion_serial"]
    return out


def desbalance():
    """max/promedio de worker_seconds entre los 8 indices de cada corrida."""
    filas = []
    for carpeta in sorted(glob.glob(os.path.join(PARTES, "bordes-*"))):
        nombre = os.path.basename(carpeta)
        if nombre == "bordes-fallo":
            continue
        _, est, p, rep = nombre.split("-")
        tiempos = []
        for js in glob.glob(os.path.join(carpeta, "part-*.json")):
            with open(js) as f:
                parte = json.load(f)
                if parte.get("total_tasks") == NUM_TAREAS:
                    tiempos.append(parte["worker_seconds"])
        if tiempos:
            filas.append({"estrategia": est, "paralelismo": int(p[1:]),
                          "desbalance": max(tiempos) / (sum(tiempos) / len(tiempos))})
    if not filas:
        return pd.DataFrame(columns=["estrategia", "paralelismo", "desbalance"])
    d = pd.DataFrame(filas)
    return d.groupby(["estrategia", "paralelismo"])["desbalance"].mean().reset_index()


def graficas(t, d):
    os.makedirs(SALIDA, exist_ok=True)
    for col, titulo, nombre in [("speedup", "Speedup", "speedup"),
                                ("eficiencia", "Eficiencia", "eficiencia"),
                                ("tiempo_prom_s", "Tiempo promedio (s)", "tiempos")]:
        plt.figure(figsize=(6, 4))
        for est, g in t.groupby("estrategia"):
            plt.plot(g["paralelismo"], g[col], marker="o", label=est)
        if col == "speedup":
            plt.plot([1, 2, 4, 8], [1, 2, 4, 8], "k--", label="ideal")
        plt.xlabel("Paralelismo (pods)"); plt.ylabel(titulo); plt.xticks([1, 2, 4, 8])
        plt.title(titulo + " por estrategia"); plt.grid(alpha=.3); plt.legend()
        plt.tight_layout(); plt.savefig(f"{SALIDA}/{nombre}.png", dpi=150); plt.close()
    if len(d):
        piv = d.pivot(index="paralelismo", columns="estrategia", values="desbalance")
        piv.plot(kind="bar", figsize=(6, 4))
        plt.ylabel("Desbalance (max / promedio)"); plt.title("Desbalance de carga")
        plt.axhline(1, color="k", ls="--"); plt.tight_layout()
        plt.savefig(f"{SALIDA}/desbalance.png", dpi=150); plt.close()


def mosaico(carpeta, filas=4, cols=6, lado=160):
    import cv2, numpy as np
    archivos = sorted(glob.glob(os.path.join(carpeta, "*.png")))[: filas * cols]
    celdas = [cv2.resize(cv2.imread(a, cv2.IMREAD_GRAYSCALE), (lado, lado)) for a in archivos]
    while len(celdas) < filas * cols:
        celdas.append(np.zeros((lado, lado), np.uint8))
    img = np.vstack([np.hstack(celdas[i * cols:(i + 1) * cols]) for i in range(filas)])
    os.makedirs(SALIDA, exist_ok=True)
    cv2.imwrite(f"{SALIDA}/mosaico.png", img)
    print(f"{SALIDA}/mosaico.png")


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "mosaico":
        mosaico(sys.argv[2])
    else:
        t, d = tabla(), desbalance()
        os.makedirs(SALIDA, exist_ok=True)
        t.to_csv(f"{SALIDA}/tabla_speedup_eficiencia.csv", index=False)
        d.to_csv(f"{SALIDA}/desbalance.csv", index=False)
        graficas(t, d)
        pd.set_option("display.float_format", lambda x: f"{x:.3f}")
        print(t.to_string(index=False)); print(); print(d.to_string(index=False))
