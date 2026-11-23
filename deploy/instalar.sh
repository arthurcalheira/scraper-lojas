#!/usr/bin/env bash
# Instala o scraper no VPS (Ubuntu/Debian) e agenda execução de hora em hora.
# Uso: bash deploy/instalar.sh   (rodar de dentro da pasta do projeto, como usuário com sudo)
set -euo pipefail

DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$DIR"

sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip xvfb

python3 -m venv .venv
.venv/bin/pip install --upgrade pip
.venv/bin/pip install -r requirements.txt
sudo .venv/bin/playwright install-deps chromium
.venv/bin/playwright install chromium

chmod +x deploy/rodar.sh
mkdir -p logs
sudo install -d -m 755 /srv/catalogo

LINHA="0 * * * * flock -n /tmp/scraper.lock $DIR/deploy/rodar.sh >> $DIR/logs/cron.log 2>&1"
( crontab -l 2>/dev/null | grep -v "$DIR/deploy/rodar.sh" ; echo "$LINHA" ) | crontab -
echo "Cron instalado:"
crontab -l | grep rodar.sh

echo "Rodando uma vez agora para testar..."
deploy/rodar.sh
