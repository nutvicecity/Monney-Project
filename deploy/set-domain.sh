#!/bin/sh
# Point the food app at a new domain name (e.g. a free DuckDNS one). Run on the droplet:
#   sh /opt/food/set-domain.sh krua-aroi.duckdns.org
# Caddy then gets the HTTPS certificate by itself. The old address keeps working too, so nothing breaks
# while you update the LINE settings (LIFF endpoint URL and webhook URL).
set -e
DIR="${FOOD_DIR:-/opt/food}"
HOST="$1"
case "$HOST" in
  ""|*[!a-z0-9.-]*|.*|*.|*..*) echo "ใช้แบบนี้: sh $DIR/set-domain.sh ชื่อ.duckdns.org (ตัวพิมพ์เล็ก ไม่ต้องมี https://)"; exit 1;;
esac
case "$HOST" in *.*) ;; *) echo "ชื่อโดเมนต้องมีจุด เช่น krua-aroi.duckdns.org"; exit 1;; esac
cd "$DIR"
[ -f Caddyfile ] && [ -f .env ] || { echo "ไม่พบ Caddyfile หรือ .env ใน $DIR"; exit 1; }

# 1) the name must already point at this server, or Caddy cannot get a certificate
MYIP=$(curl -s --max-time 5 http://169.254.169.254/metadata/v1/interfaces/public/0/ipv4/address || true)
case "$MYIP" in *[!0-9.]*|"") MYIP="";; esac      # not an IPv4 address (no metadata service): skip the comparison
GOT=$(getent hosts "$HOST" 2>/dev/null | awk '{print $1; exit}')
if [ -z "$GOT" ]; then echo "ยังไม่พบ $HOST ใน DNS: ตั้งค่าที่ duckdns.org ให้ชี้มาที่ IP ${MYIP:-ของเซิร์ฟเวอร์} ก่อน รอ 1-2 นาที แล้วรันใหม่"; exit 1; fi
if [ -n "$MYIP" ] && [ "$GOT" != "$MYIP" ]; then echo "$HOST ชี้ไปที่ $GOT แต่เซิร์ฟเวอร์นี้คือ $MYIP แก้ที่ duckdns.org ก่อน"; exit 1; fi

# 2) keep the old host(s) next to the new one
cp Caddyfile Caddyfile.bak; cp .env .env.bak
OLD=""
for h in $(sed -n 's/^\([^ #].*\) {$/\1/p' Caddyfile.bak | head -1 | tr -d ','); do   # first site line: "a, b {"
  [ "$h" = "$HOST" ] || { OLD="$h"; break; }
done
{
  if [ -n "$OLD" ]; then echo "$HOST, $OLD {"; else echo "$HOST {"; fi
  echo "  reverse_proxy app:8000"
  echo "}"
} > Caddyfile

# 3) the app builds its links (QR, referral, payment pages) from this
grep -v '^PUBLIC_BASE_URL=' .env.bak > .env
echo "PUBLIC_BASE_URL=https://$HOST" >> .env
chmod 600 .env

sh "$DIR/apply.sh"
echo
echo "เสร็จแล้ว: https://$HOST/food"
echo "ต่อไป: ใน LINE Developers เปลี่ยน LIFF Endpoint URL เป็น https://$HOST/food และ Webhook URL เป็น https://$HOST/callback"
echo "ถ้าผิดพลาด: cp Caddyfile.bak Caddyfile; cp .env.bak .env; sh apply.sh"
