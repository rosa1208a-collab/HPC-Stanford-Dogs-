# Creación de las máquinas virtuales (Azure for Students)

## Infraestructura
| VM | Rol | IP privada | Disco |
|---|---|---|---|
| lider | control-plane k3s + servidor NFS | 10.0.0.4 | 64 GB |
| worker1 | worker | 10.0.0.5 | 30 GB |
| worker2 | worker | 10.0.0.6 | 30 GB |

- Región: North Central US
- Tamaño: Standard_B2als_v2 (2 vCPU, 4 GB RAM)
- Sistema operativo: Ubuntu Server 24.04 LTS x64
- Usuario: azureuser, autenticación por clave pública SSH
- Grupo de recursos: rg-hpc-k3s

## Decisiones y problemas encontrados
La suscripción tiene una política de Azure ("Allowed resource deployment
regions") que solo permite: westus, westus2, norwayeast, northcentralus y
canadacentral. En westus2 los tamaños adecuados estaban bloqueados
(NotAvailableForSubscription). Se consultaron los tamaños sin restricciones con
`az vm list-skus` y se eligió northcentralus por permitir B2als_v2 en x64.

La cuota de la suscripción es de 3 IP públicas, por lo que se creó una por VM.

## Comando utilizado (Azure CLI)
    az vm create -g rg-hpc-k3s -n lider -l northcentralus \
      --image Ubuntu2404 --size Standard_B2als_v2 \
      --vnet-name pruebaVNET --subnet pruebaSubnet \
      --private-ip-address 10.0.0.4 \
      --admin-username azureuser --ssh-key-values ~/.ssh/id_rsa.pub \
      --os-disk-size-gb 64 --nsg-rule SSH

worker1 y worker2 se crearon igual, con IPs 10.0.0.5 y 10.0.0.6 y disco de 30 GB.

## Instalación de k3s
Ver `instalar-k3s.sh`. Se instaló el servidor en lider y los workers se unieron
con el token del nodo por la red privada (puerto 6443).

## Verificación
`kubectl get nodes -o wide` muestra los tres nodos en estado Ready
(captura en `evidencias/`).
