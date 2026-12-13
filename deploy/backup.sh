#!/bin/sh
# Nightly backup of the food app: database + photos -> /opt/food/backups/food-YYYYmmdd-HHMM.zip, kept 14 days.
# Installed as a cron job by update.sh. Run by hand any time:  sh /opt/food/backup.sh
set -e
DIR="${BACKUP_DIR:-/opt/food/backups}"
KEEP_DAYS="${KEEP_DAYS:-14}"
mkdir -p "$DIR" && chmod 700 "$DIR"
F="$DIR/food-$(date +%Y%m%d-%H%M).zip"
docker compose -f /opt/food/docker-compose.yml exec -T app python -m app.food.backup > "$F.part"
[ -s "$F.part" ] || { rm -f "$F.part"; echo "$(date) backup failed: empty file"; exit 1; }
mv "$F.part" "$F"
find "$DIR" -name 'food-*.zip' -mtime +"$KEEP_DAYS" -delete
echo "$(date) backup ok: $F ($(du -h "$F" | cut -f1))"
