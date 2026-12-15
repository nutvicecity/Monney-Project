#!/bin/sh
# ย้ายฐานข้อมูลจาก Railway: ./migrate-data.sh <seller|realestate> <path/to/bot.db>
# (ดาวน์โหลด bot.db จาก Railway ก่อน เช่น `railway ssh` แล้ว cat /data/bot.db > bot.db)
set -e
svc="$1"; db="$2"
docker compose stop "$svc"
docker compose run --rm --no-deps -v "$(realpath "$db"):/in/bot.db:ro" --entrypoint cp "$svc" /in/bot.db /data/bot.db
docker compose start "$svc"
