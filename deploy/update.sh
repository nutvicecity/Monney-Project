#!/bin/sh
# Update the food app on the server from GitHub. Run on the droplet:  sh /opt/food/update.sh
# Uses a read-only GitHub deploy key (no token to type, no expiry). .env and the database are never touched.
set -e
# "set-admin" (sent by the GitHub workflow "Set owner password"): read the new owner password from stdin,
# write it to .env as ADMIN_TOKEN and restart. The password never appears in a command line or a log.
if [ "$SSH_ORIGINAL_COMMAND" = "set-admin" ]; then
  read -r NEWTOK
  case "$NEWTOK" in *[!A-Za-z0-9]*|"") echo "รหัสต้องเป็นตัวอังกฤษ/ตัวเลขล้วน"; exit 1;; esac
  [ "${#NEWTOK}" -ge 12 ] || { echo "รหัสต้องยาวอย่างน้อย 12 ตัว"; exit 1; }
  sed -i '/^ADMIN_TOKEN=/d' /opt/food/.env && echo "ADMIN_TOKEN=$NEWTOK" >> /opt/food/.env
  sh /opt/food/apply.sh && echo "ตั้งรหัสเจ้าของเรียบร้อย"
  exit $?
fi
BRANCH="${BRANCH:-main}"
KEY="${DEPLOY_KEY:-/root/.ssh/food_deploy}"
[ -f "$KEY" ] || { echo "ไม่พบ deploy key ที่ $KEY (สร้างด้วย: ssh-keygen -t ed25519 -f $KEY -N \"\" แล้วเพิ่ม $KEY.pub ใน GitHub > repo > Settings > Deploy keys)"; exit 1; }
export GIT_SSH_COMMAND="ssh -i $KEY -o IdentitiesOnly=yes -o StrictHostKeyChecking=accept-new"
rm -rf /tmp/src
trap 'rm -rf /tmp/src' EXIT
git clone -q --depth 1 -b "$BRANCH" git@github.com:nutvicecity/Monney-Project.git /tmp/src
mkdir -p /opt/food/app
cp -r /tmp/src/app/food /tmp/src/app/config.py /tmp/src/app/omise.py /tmp/src/app/line_api.py /opt/food/app/
cp /tmp/src/requirements.food.txt /tmp/src/Dockerfile.food /opt/food/
cp /tmp/src/deploy/set-domain.sh /opt/food/set-domain.sh
cp /tmp/src/deploy/backup.sh /opt/food/backup.sh
# nightly backup at 20:17 server time (= 03:17 in Thailand on a UTC droplet), see backup.sh
mkdir -p /opt/food/backups && chmod 700 /opt/food/backups
printf 'SHELL=/bin/sh\nPATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin\n17 20 * * * root sh /opt/food/backup.sh >> /opt/food/backups/backup.log 2>&1\n' > /etc/cron.d/food-backup
# keep this script itself current too
cp /tmp/src/deploy/update.sh /opt/food/update.sh.new && mv /opt/food/update.sh.new /opt/food/update.sh   # mv, so the running script is not overwritten in place
sh /opt/food/apply.sh
