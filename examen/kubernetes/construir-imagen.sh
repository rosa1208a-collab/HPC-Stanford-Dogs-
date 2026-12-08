#!/bin/bash
# Construye bordes:1.0 para amd64 y arm64 y la sube a GHCR.
# Se corre desde la raíz del repo (donde está el Dockerfile), en la rama del examen
# (el worker.py de aquí ya trae ESTRATEGIA block/cyclic/lpt).
#
# Uso:
#   export GHCR_USER=tu_usuario_github
#   export GHCR_TOKEN=ghp_xxx      # token clásico con permiso write:packages
#   ./examen/kubernetes/construir-imagen.sh
set -e

: "${GHCR_USER:?Pon tu usuario: export GHCR_USER=...}"
: "${GHCR_TOKEN:?Pon tu token: export GHCR_TOKEN=...}"

USUARIO=$(echo "$GHCR_USER" | tr '[:upper:]' '[:lower:]')   # GHCR solo acepta minúsculas
IMAGEN="ghcr.io/$USUARIO/bordes:1.0"

cd "$(dirname "$0")/../.."     # raíz del repo

echo ">> Login en GHCR"
echo "$GHCR_TOKEN" | docker login ghcr.io -u "$GHCR_USER" --password-stdin

echo ">> Emulador para poder construir arm64 en una máquina amd64"
docker run --privileged --rm tonistiigi/binfmt --install arm64

echo ">> Builder multiplataforma"
docker buildx create --name multi --use 2>/dev/null || docker buildx use multi
docker buildx inspect --bootstrap

echo ">> Construyendo y subiendo $IMAGEN (amd64 + arm64)"
docker buildx build \
  --platform linux/amd64,linux/arm64 \
  --label org.opencontainers.image.source=https://github.com/rosa1208a-collab/HPC-Stanford-Dogs- \
  -t "$IMAGEN" \
  --push .

echo ">> Revisando que trae las dos arquitecturas"
docker buildx imagetools inspect "$IMAGEN"

cat <<EOF

Listo, ya está en GHCR: $IMAGEN

Falta hacerla pública (solo se puede desde la página):
  github.com/$USUARIO -> Packages -> bordes -> Package settings
  -> Change visibility -> Public

Después, en job.yaml cambia TU_USUARIO:
  sed -i "s/TU_USUARIO/$USUARIO/" examen/kubernetes/job.yaml

Y pruébala desde cualquier VM (sin login):
  docker logout ghcr.io; docker pull $IMAGEN
EOF
