#!/bin/sh
# Update the food app on the server from GitHub. Run on the droplet:  sh /opt/food/update.sh
# It asks for a read-only GitHub token (typed hidden, never stored) and keeps .env and the database untouched.
set -e
BRANCH="${BRANCH:-ccr-317251aa-b7n7g3}"
printf "GitHub read-only token: "; stty -echo; read -r T; stty echo; echo
rm -rf /tmp/src
git clone -q --depth 1 -b "$BRANCH" "https://x-access-token:${T}@github.com/nutvicecity/Monney-Project.git" /tmp/src
mkdir -p /opt/food/app
cp -r /tmp/src/app/food /tmp/src/app/config.py /opt/food/app/
cp /tmp/src/requirements.food.txt /tmp/src/Dockerfile.food /opt/food/
rm -rf /tmp/src
sh /opt/food/apply.sh
