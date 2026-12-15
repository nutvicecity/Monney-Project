#!/bin/sh
# Runs on the bots droplet as the ONLY thing the GitHub deploy key may do (authorized_keys: command="...",restrict).
# Commands arrive in SSH_ORIGINAL_COMMAND; data (code, .env text, database) arrives on stdin:
#   deploy                      stdin = tar.gz of the repo -> unpack to /opt/bots, rebuild, restart
#   env <seller|realestate> [live]   stdin = the app's .env text -> deploy/env.<name>  (without "live": no daily pushes)
#   restore <seller|realestate> stdin = bot.db -> replaces that app's database (keeps a copy of the old one)
#   status | logs <name>        show containers / last log lines
set -eu
ROOT=${BOTS_ROOT:-/opt/bots}
D="$ROOT/deploy"
cd "$ROOT"
set -- ${SSH_ORIGINAL_COMMAND:-}
cmd="${1:-}"; name="${2:-}"; live="${3:-}"

case "$name" in ""|seller|realestate) ;; *) echo "unknown app: $name"; exit 1;; esac

domains() {   # HTTPS names for the droplet's own IP (sslip.io), written once
  if [ ! -f "$D/.env" ]; then
    ip=$(curl -fs http://169.254.169.254/metadata/v1/interfaces/public/0/ipv4/address)
    dash=$(echo "$ip" | tr . -)
    printf 'SELLER_DOMAIN=seller.%s.sslip.io\nREALESTATE_DOMAIN=realestate.%s.sslip.io\n' "$dash" "$dash" > "$D/.env"
  fi
}
compose() { (cd "$D" && docker compose "$@"); }

case "$cmd" in
  deploy)
    tar xzf - -C "$ROOT"
    domains
    for n in seller realestate; do
      [ -f "$D/env.$n" ] || { echo "env.$n missing: run the 'env' step first (secrets BOTS_ENV_SELLER / BOTS_ENV_REALESTATE)"; exit 1; }
    done
    compose up -d --build
    docker image prune -f >/dev/null 2>&1 || true
    compose ps
    ;;
  env)
    [ -n "$name" ] || { echo "env needs an app name"; exit 1; }
    domains
    . "$D/.env"
    dom=$SELLER_DOMAIN; [ "$name" = realestate ] && dom=$REALESTATE_DOMAIN
    tmp="$D/env.$name.new"
    drop='^(PUBLIC_BASE_URL|NICHE|DB_PATH|PORT)='
    [ "$live" = live ] || drop='^(PUBLIC_BASE_URL|NICHE|DB_PATH|PORT|MARKETING_DAILY|REMINDERS_DAILY)='
    tr -d '\r' | grep -v -E "$drop" > "$tmp"
    grep -q '^LINE_CHANNEL_SECRET=.\+' "$tmp" || { rm -f "$tmp"; echo "that text has no LINE_CHANNEL_SECRET: not saved"; exit 1; }
    echo "PUBLIC_BASE_URL=https://$dom" >> "$tmp"
    if [ "$live" != live ]; then
      # until the LINE webhook points here, Railway still runs the same bot: do not send customers everything twice
      printf 'MARKETING_DAILY=false\nREMINDERS_DAILY=false\n' >> "$tmp"
    fi
    chmod 600 "$tmp"; mv "$tmp" "$D/env.$name"
    echo "saved env.$name (${live:-test mode: daily pushes off})"
    ;;
  restore)
    [ -n "$name" ] || { echo "restore needs an app name"; exit 1; }
    f="/tmp/restore-$name.db"
    cat > "$f"
    head -c 15 "$f" | grep -q 'SQLite format 3' || { rm -f "$f"; echo "not a SQLite file: nothing changed"; exit 1; }
    compose stop "$name"
    compose run -T --rm --no-deps -v "$f:/in/bot.db:ro" --entrypoint sh "$name" -c 'test -f /data/bot.db && cp /data/bot.db /data/bot.db.before-restore; cp /in/bot.db /data/bot.db; rm -f /data/bot.db-wal /data/bot.db-shm'
    rm -f "$f"
    compose start "$name"
    echo "restored $name"
    ;;
  status) compose ps ;;
  logs)   compose logs --tail 60 ${name:+"$name"} ;;
  *) echo "unknown command"; exit 1 ;;
esac
