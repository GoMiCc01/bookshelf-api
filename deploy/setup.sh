#!/usr/bin/env bash
# Перше встановлення на сервері (Ubuntu 22.04). Запуск: sudo bash setup.sh
set -euo pipefail
REPO=https://github.com/GoMiCc01/bookshelf-api.git
BRANCH=${BRANCH:-main}
DIR=/opt/bookshelf-api

apt-get install -y git python3-venv
id bookshelf >/dev/null 2>&1 || useradd --system --home-dir "$DIR" --shell /usr/sbin/nologin bookshelf
if [ ! -d "$DIR/.git" ]; then
    mkdir -p "$DIR" && chown bookshelf:bookshelf "$DIR"
    sudo -u bookshelf git clone --branch "$BRANCH" "$REPO" "$DIR"
fi
sudo -u bookshelf python3 -m venv "$DIR/.venv"
sudo -u bookshelf "$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"

install -m 644 "$DIR/deploy/bookshelf-api.service" /etc/systemd/system/bookshelf-api.service
systemctl daemon-reload
systemctl enable --now bookshelf-api
echo "Готово. Створіть ключ: sudo -u bookshelf BOOKSHELF_DB=/var/lib/bookshelf-api/bookshelf.db $DIR/.venv/bin/python $DIR/manage.py create-key NAME"
