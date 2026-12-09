#!/usr/bin/env bash
# Оновлення на сервері з git: sudo bash /opt/bookshelf-api/deploy/deploy.sh
# Тягне свіжий код, оновлює залежності, перезапускає сервіс і перевіряє, що він відповідає.
set -euo pipefail
DIR=/opt/bookshelf-api
BRANCH=${BRANCH:-main}
URL=https://api.oleksandr-koval.politechlinux.webuniverseua.com

cd "$DIR"
sudo -u bookshelf git fetch --quiet origin
sudo -u bookshelf git checkout --quiet "$BRANCH"
sudo -u bookshelf git reset --quiet --hard "origin/$BRANCH"
sudo -u bookshelf .venv/bin/pip install -q -r requirements.txt
systemctl restart bookshelf-api

for _ in $(seq 1 20); do
    curl -fsS http://127.0.0.1:8001/health >/dev/null 2>&1 && break
    sleep 0.5
done
echo "local : $(curl -fsS http://127.0.0.1:8001/version)"
echo "public: $(curl -fsS "$URL/version")"
