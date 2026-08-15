#!/bin/bash
set -e
WEB=/home/webapp
APP=$WEB/filemanager.py
HTML=$WEB/filemanager.html
PORT=8081
BASE=https://cdn.jsdelivr.net/gh/1358484518/websockets@cursor/file-manager-545e

mkdir -p "$WEB" /home/files
curl -fsSL -o "$APP" "$BASE/web/filemanager.py"
curl -fsSL -o "$HTML" "$BASE/web/filemanager.html"
chmod 755 "$APP"

pkill -f /home/webapp/filemanager.py 2>/dev/null || true

printf '%s\n' \
'[Unit]' \
'Description=Home files web manager' \
'After=network.target' \
'' \
'[Service]' \
'Type=simple' \
'WorkingDirectory=/home/webapp' \
"ExecStart=/usr/bin/python3 $APP" \
'Restart=always' \
'RestartSec=3' \
"Environment=FILEMANAGER_PORT=$PORT" \
'' \
'[Install]' \
'WantedBy=multi-user.target' \
> /etc/systemd/system/filemanager.service

systemctl daemon-reload
systemctl enable --now filemanager
systemctl restart filemanager
sleep 1

echo "==== 本机探测 ===="
curl -sS -m 5 -o /dev/null -w "127.0.0.1:$PORT -> HTTP %{http_code}\n" "http://127.0.0.1:$PORT/" || true
systemctl --no-pager --full status filemanager | head -20
echo
echo "首页入口: http://$(hostname -I | awk '{print $1}')/filemanager.html"
echo "直连后端: http://$(hostname -I | awk '{print $1}'):$PORT/"
