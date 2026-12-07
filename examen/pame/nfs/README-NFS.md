# Configuración de almacenamiento compartido NFS en Azure

## 1. Objetivo

Configurar un sistema de almacenamiento compartido mediante NFS (Network File System) en un clúster de Kubernetes desplegado en Azure. El objetivo es permitir que los nodos trabajadores accedan a los mismos archivos almacenados en el nodo principal.

## 2. Infraestructura utilizada

Se utilizaron tres máquinas virtuales con Ubuntu 24.04.5 LTS:

| Máquina virtual | Dirección IP privada | Función |
|---|---|---|
| lider | 10.0.0.4 | Servidor NFS |
| worker1 | 10.0.0.5 | Nodo trabajador |
| worker2 | 10.0.0.6 | Nodo trabajador |

## 3. Configuración del servidor NFS

En el nodo principal (`lider`) se preparó el directorio compartido:

```bash
sudo mkdir -p /srv/datos/entrada
sudo mkdir -p /srv/datos/salida
```

Se configuró NFS para compartir el directorio `/srv/datos` con las direcciones IP privadas de los nodos trabajadores.

Las exportaciones se verificaron mediante:

```bash
sudo exportfs -v
```

Las direcciones autorizadas en las exportaciones NFS fueron:

- 10.0.0.4 (lider, para las pruebas de almacenamiento desde el nodo principal)
- 10.0.0.5 (worker1)
- 10.0.0.6 (worker2)

## 4. Montaje en los nodos trabajadores

En ambos nodos trabajadores se montó el almacenamiento compartido en:

```text
/mnt/datos
```

El origen del montaje fue:

```text
10.0.0.4:/srv/datos
```

Se verificó con:

```bash
findmnt /mnt/datos
```

El sistema de archivos reportado fue NFS4, con permisos de lectura y escritura.

## 5. Disponibilidad del conjunto de datos

Se comprobó que los dos nodos trabajadores podían acceder al conjunto de datos Stanford Dogs almacenado en:

```text
/mnt/datos/entrada/stanforddogs
```

La cantidad de archivos se verificó con:

```bash
find /mnt/datos/entrada/stanforddogs -type f | wc -l
```

El resultado fue de 5,000 archivos en worker1 y 5,000 archivos en worker2.

## 6. Prueba de almacenamiento compartido

Para comprobar el funcionamiento del almacenamiento, se creó un archivo desde worker1:

```bash
echo "Prueba NFS desde worker1" | sudo tee /mnt/datos/entrada/prueba_pame.txt
```

Posteriormente, desde el nodo principal se consultó el contenido:

```bash
cat /srv/datos/entrada/prueba_pame.txt
```

El resultado obtenido fue:

```text
Prueba NFS desde worker1
```

Esto confirmó que los archivos creados desde un nodo trabajador están disponibles desde el servidor NFS.

## 7. Resultados

La configuración permitió compartir correctamente el directorio `/srv/datos` entre el nodo principal y los dos nodos trabajadores.

Se comprobó que:

- Ambos trabajadores tienen montado el almacenamiento NFS.
- Los dos trabajadores pueden consultar las 5,000 imágenes del conjunto de datos.
- Los archivos creados desde un trabajador pueden consultarse desde el servidor principal.
- El montaje utiliza NFS versión 4.2.

## 8. Conclusión

La implementación de NFS en Azure permitió centralizar el almacenamiento del conjunto de datos Stanford Dogs y compartirlo entre los nodos del clúster. Las pruebas realizadas confirmaron que los trabajadores pueden acceder a los mismos archivos, lo cual facilita el procesamiento distribuido y evita tener que mantener una copia independiente del conjunto de datos en cada máquina.
