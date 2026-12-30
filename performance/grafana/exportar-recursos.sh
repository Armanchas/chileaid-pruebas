#!/usr/bin/env bash
# Publica la CPU y la memoria de los contenedores de ChileAid en Prometheus (vía Pushgateway).
export LC_ALL=C
proyecto="${1:-chileaid-pruebas}"
destino="${PUSHGATEWAY:-http://localhost:9091}/metrics/job/recursos"

while true; do
  docker stats --no-stream \
    --format '{{.Name}} {{.CPUPerc}} {{.MemUsage}}' \
    $(docker ps -q --filter "label=com.docker.compose.project=$proyecto") 2>/dev/null \
    | awk -v p="$proyecto" '{
        servicio=$1; sub("^" p "-", "", servicio); sub("-[0-9]+$", "", servicio);
        cpu=$2; gsub("%","",cpu);
        v=$3; u=v; gsub(/[A-Za-z]/,"",v); gsub(/[0-9.]/,"",u);
        if (u=="GiB") v*=1073741824; else if (u=="MiB") v*=1048576; else if (u=="KiB") v*=1024;
        printf "recurso_cpu_porcentaje{servicio=\"%s\"} %s\n", servicio, cpu;
        printf "recurso_memoria_bytes{servicio=\"%s\"} %.0f\n", servicio, v }' \
    | curl -s --data-binary @- "$destino"
done
