salida="${1:-resultados/recursos.csv}"
mkdir -p "$(dirname "$salida")"
echo "tiempo,contenedor,cpu_pct,memoria_mb" > "$salida"
while true; do
  docker stats --no-stream --format '{{.Name}},{{.CPUPerc}},{{.MemUsage}}' \
    | grep -E 'backend|db' \
    | awk -F, -v t="$(date +%H:%M:%S)" '{
        gsub("%","",$2); split($3,m," / ");
        v=m[1]; u=v; gsub(/[0-9.]/,"",u); gsub(/[A-Za-z]/,"",v);
        if (u=="GiB") v=v*1024; else if (u=="KiB") v=v/1024;
        printf "%s,%s,%s,%.1f\n", t,$1,$2,v }' >> "$salida"
done
