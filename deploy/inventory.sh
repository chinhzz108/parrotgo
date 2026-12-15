#!/bin/sh
# Read-only inventory. Does not print environment variables, tokens or transcripts.
set -eu
date -u '+%Y-%m-%dT%H:%M:%SZ'
uname -srmo
docker compose version
docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Ports}}\t{{.Status}}'
for container in $(docker ps -q); do
  docker inspect --format 'name={{.Name}} image={{.Config.Image}} image_id={{.Image}} mounts={{json .Mounts}} networks={{json .NetworkSettings.Networks}}' "$container"
done
free -m
df -h
docker stats --no-stream --format 'table {{.Name}}\t{{.CPUPerc}}\t{{.MemUsage}}\t{{.MemPerc}}'
docker network ls
