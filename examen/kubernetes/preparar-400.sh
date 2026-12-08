#!/bin/bash
# Se corre en el LÍDER (el servidor NFS).
# Copia las primeras 400 fotos del dataset a /srv/datos/entrada/prueba400
# y limpia la salida de la prueba anterior, si la hay.
set -e

ORIGEN=/srv/datos/entrada/stanforddogs
DESTINO=/srv/datos/entrada/prueba400
SALIDA=/srv/datos/salida/prueba400

sudo rm -rf "$DESTINO" "$SALIDA"
sudo mkdir -p "$DESTINO" "$SALIDA"

# mismas 400 siempre (orden alfabético), conservando la carpeta de cada raza
cd "$ORIGEN"
find . -type f \( -iname '*.jpg' -o -iname '*.jpeg' -o -iname '*.png' \) | sort | head -n 400 \
  | xargs -d '\n' sudo cp --parents -t "$DESTINO"

# los pods corren con usuario 1000
sudo chown -R 1000:1000 "$DESTINO" "$SALIDA"

echo "Fotos en $DESTINO: $(find "$DESTINO" -type f | wc -l)"
