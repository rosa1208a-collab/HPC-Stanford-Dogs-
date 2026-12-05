#!/bin/bash
# Uso:
#   Líder:   ./instalar-k3s.sh lider 10.0.0.4
#   Worker:  ./instalar-k3s.sh worker 10.0.0.5 10.0.0.4 TOKEN
set -e
ROL=$1
IP_PROPIA=$2

if [ "$ROL" = "lider" ]; then
  curl -sfL https://get.k3s.io | sudo sh -s - server \
    --node-ip "$IP_PROPIA" --advertise-address "$IP_PROPIA" --tls-san "$IP_PROPIA"
  echo "Token:"; sudo cat /var/lib/rancher/k3s/server/node-token
else
  IP_LIDER=$3; TOKEN=$4
  curl -sfL https://get.k3s.io | \
    K3S_URL="https://$IP_LIDER:6443" K3S_TOKEN="$TOKEN" \
    sudo -E sh -s - agent --node-ip "$IP_PROPIA"
fi
