#!/bin/sh
# Run once on ai20k after reviewing this checkout and completing production setup.
set -eu
if [ "$(id -u)" != 0 ]; then
    echo 'Run: sudo sh deploy/install-autodeploy.sh' >&2
    exit 1
fi
cd /home/nvuoc/parrotgo
command -v python3 >/dev/null
command -v docker >/dev/null
command -v curl >/dev/null
docker compose version >/dev/null
test -f .env
test -f docker-compose.production.yml
test -f /opt/parrotgo/Caddyfile
install -d -m 700 /opt/parrotgo-autodeploy /var/lib/parrotgo-autodeploy
install -m 600 deploy/autodeploy.py /opt/parrotgo-autodeploy/autodeploy.py
install -m 600 deploy/autodeploy.ai20k.json /etc/parrotgo-autodeploy.json
install -m 644 deploy/parrotgo-autodeploy.service /etc/systemd/system/parrotgo-autodeploy.service
install -m 644 deploy/parrotgo-autodeploy.timer /etc/systemd/system/parrotgo-autodeploy.timer
systemctl daemon-reload
# Enable only after a successful first deployment; a failure leaves maintenance in place.
systemctl start parrotgo-autodeploy.service
systemctl enable --now parrotgo-autodeploy.timer
echo 'Autodeploy installed. Inspect: sudo journalctl -u parrotgo-autodeploy.service -n 30 --no-pager'
