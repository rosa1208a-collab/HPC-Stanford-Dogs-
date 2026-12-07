# Configuración de red

- Red virtual: pruebaVNET, espacio de direcciones 10.0.0.0/16
- Subred: pruebaSubnet
- Región: North Central US

## IPs privadas (fijas)
| VM | IP privada |
|---|---|
| lider | 10.0.0.4 |
| worker1 | 10.0.0.5 |
| worker2 | 10.0.0.6 |

Azure reserva las primeras direcciones de la subred (.0 a .3), por lo que la
primera usable es 10.0.0.4.

## Tráfico
- El tráfico del clúster (API 6443, kubelet, NFS 2049) viaja por la red privada.
  Azure permite el tráfico entre VMs de la misma VNet (regla AllowVnetInBound).
- k3s se instaló con `--node-ip` en la IP privada de cada nodo.
- Solo se expone SSH (puerto 22) a internet mediante IP pública.

## Verificación
Ping entre nodos y `kubectl get nodes -o wide` (capturas en `evidencias/`).
