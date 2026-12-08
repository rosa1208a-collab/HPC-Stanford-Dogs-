# Persona 3: imagen en GHCR, PV/PVC y Job

Clúster: `lider` (10.0.0.4), `worker1` (10.0.0.5), `worker2` (10.0.0.6) con k3s.
El NFS lo tiene el líder en `/srv/datos` (ver `examen/pame/nfs/README-NFS.md`).

## Archivos

| Archivo | Para qué |
|---|---|
| `construir-imagen.sh` | Construye `bordes:1.0` para amd64 y arm64 y la sube a GHCR |
| `pv.yaml` | Le dice a k3s dónde está el almacenamiento: el NFS del líder |
| `pvc.yaml` | Pide usar ese espacio (`pvc-nfs-examen`, el mismo que usan los experimentos) |
| `job.yaml` | Job indexado: 6 pods a la vez con la imagen de GHCR y el PVC |
| `preparar-400.sh` | En el líder, copia 400 fotos a `/srv/datos/entrada/prueba400` |
| `prueba-400.sh` | Aplica PV → PVC → Job, espera y guarda evidencias |

## 1. La imagen

Desde la raíz del repo, en la rama del examen (su `worker.py` ya tiene `ESTRATEGIA`):

```bash
export GHCR_USER=tu_usuario
export GHCR_TOKEN=ghp_...        # token clásico con write:packages
./examen/kubernetes/construir-imagen.sh
```

Después hay que ponerla **pública** en GitHub: Packages → bordes → Package settings → Change visibility → Public.
Ya queda lista cuando desde cualquier VM jala esto sin hacer login:

```bash
docker pull ghcr.io/tu_usuario/bordes:1.0
```

Y en el job hay que poner tu usuario:

```bash
sed -i "s/TU_USUARIO/tu_usuario/" examen/kubernetes/job.yaml
```

## 2. Los YAML, en orden

```bash
kubectl apply -f pv.yaml
kubectl apply -f pvc.yaml      # debe quedar Bound
kubectl apply -f job.yaml
```

- PV: NFS `10.0.0.4:/srv/datos`, `ReadWriteMany`, `Retain`, sin storageClass para que k3s no use `local-path`.
- PVC: se amarra directo al PV con `volumeName`.
- Job: `completionMode: Indexed`, 6 tareas en paralelo. Tiene `topologySpreadConstraints`
  para que caigan 2 pods en cada nodo, y una toleration por si el líder tiene el taint de control-plane.
  Dentro del pod, `/data` es `/srv/datos`.

## 3. Prueba de 400 fotos

En el líder:

```bash
./preparar-400.sh
./prueba-400.sh
```

Nota: en k3s, si `kubectl` pide permisos, usa `sudo k3s kubectl` o
`export KUBECONFIG=/etc/rancher/k3s/k3s.yaml` con `sudo chmod 644` a ese archivo.

Qué revisar:
- `kubectl get pods -l job-name=bordes-prueba-400 -o wide`: la columna NODE tiene que mostrar `lider`, `worker1` y `worker2` (2 y 2 y 2).
- `/srv/datos/salida/prueba400/edges/`: 400 PNG de bordes, y `part-0000.csv` … `part-0005.csv`.

Todo queda guardado en `examen/kubernetes/evidencias/` (nodos, pv-pvc, pods, pods por nodo, logs, resumen).

## Si algo falla

- **Pod en `ContainerCreating` con error de mount**: falta la IP de ese nodo en `/etc/exports` del líder
  (ya pasó con 10.0.0.4, ver `incidencia_nfs.txt`), o el nodo no tiene `nfs-common`.
- **`ImagePullBackOff`**: la imagen sigue privada en GHCR o el usuario en `job.yaml` está mal.
- **Pods en `Pending`**: el líder no acepta pods o no hay CPU; revisa `kubectl describe pod`.
- **`Permission denied` al escribir**: `sudo chown -R 1000:1000 /srv/datos/salida`.
