#!/bin/bash
# Se corre en el LÍDER, después de preparar-400.sh.
# Aplica PV, PVC y Job en orden, espera a que acabe y guarda evidencias.
set -e
cd "$(dirname "$0")"
EVID=evidencias
mkdir -p "$EVID"

if grep -q TU_USUARIO job.yaml; then
  echo "Primero cambia TU_USUARIO en job.yaml por tu usuario de GitHub"; exit 1
fi

kubectl get nodes -o wide | tee "$EVID/nodos.txt"

echo ">> 1. PV"
kubectl apply -f pv.yaml
echo ">> 2. PVC"
kubectl apply -f pvc.yaml
kubectl wait --for=jsonpath='{.status.phase}'=Bound pvc/pvc-nfs-examen --timeout=60s
kubectl get pv,pvc | tee "$EVID/pv-pvc.txt"

echo ">> 3. Job"
kubectl delete job bordes-prueba-400 --ignore-not-found
INICIO=$(date +%s)
kubectl apply -f job.yaml
kubectl wait --for=condition=complete job/bordes-prueba-400 --timeout=15m
FIN=$(date +%s)

echo ">> Pods y en qué nodo cayó cada uno"
kubectl get pods -l job-name=bordes-prueba-400 -o wide | tee "$EVID/pods.txt"
echo
echo "Pods por nodo:"
kubectl get pods -l job-name=bordes-prueba-400 -o jsonpath='{range .items[*]}{.spec.nodeName}{"\n"}{end}' \
  | sort | uniq -c | tee "$EVID/pods-por-nodo.txt"

kubectl describe job bordes-prueba-400 > "$EVID/describe-job.txt"
kubectl logs -l job-name=bordes-prueba-400 --tail=3 --prefix --max-log-requests=10 > "$EVID/logs.txt"

echo
echo ">> Resultado en /srv/datos/salida/prueba400"
FOTOS=$(find /srv/datos/salida/prueba400/edges -type f -name '*.png' | wc -l)
PARTES=$(ls /srv/datos/salida/prueba400/part-*.csv | wc -l)
{
  echo "Tiempo del Job: $((FIN - INICIO)) s"
  echo "Fotos procesadas: $FOTOS de 400"
  echo "Partes CSV: $PARTES de 6"
} | tee "$EVID/resumen.txt"
