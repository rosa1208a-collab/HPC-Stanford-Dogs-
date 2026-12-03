#!/bin/sh
set -eu

project_dir=$(CDPATH= cd -- "$(dirname -- "$0")/.." && pwd)
config_path="$project_dir/kind-config.local.yaml"

cat > "$config_path" <<EOF
kind: Cluster
apiVersion: kind.x-k8s.io/v1alpha4

nodes:
  - role: control-plane

  - role: worker
    extraMounts:
      - hostPath: "$project_dir/datos"
        containerPath: /data

  - role: worker
    extraMounts:
      - hostPath: "$project_dir/datos"
        containerPath: /data

  - role: worker
    extraMounts:
      - hostPath: "$project_dir/datos"
        containerPath: /data
EOF

printf 'Configuración de Kind generada: %s\n' "$config_path"
