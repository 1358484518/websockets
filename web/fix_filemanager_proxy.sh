#!/bin/bash
# 让文件管理器走 80 端口 /fm/，解决 Failed to fetch
set -e

python3 - <<'PY'
from pathlib import Path
p = Path("/home/webapp/filemanager.html")
if p.exists():
    t = p.read_text(encoding="utf-8")
    t = t.replace(
        'const API = (location.port === "8081") ? "" : (location.protocol + "//" + location.hostname + ":8081");',
        'const API = (location.port === "8081") ? "" : "/fm";'
    )
    t = t.replace(
        'const API=(location.port==="8081")?"":(location.protocol+"//"+location.hostname+":8081");',
        'const API=(location.port==="8081")?"":"/fm";'
    )
    p.write_text(t, encoding="utf-8")
    print("updated", p)
else:
    print("missing", p)
PY

mkdir -p /etc/nginx/snippets
printf '%s\n' \
'location /fm/ {' \
'    proxy_pass http://127.0.0.1:8081/;' \
'    proxy_http_version 1.1;' \
'    proxy_set_header Host $host;' \
'    proxy_set_header X-Real-IP $remote_addr;' \
'    client_max_body_size 8G;' \
'    proxy_read_timeout 3600;' \
'    proxy_buffering off;' \
'}' \
> /etc/nginx/snippets/filemanager.conf

python3 - <<'PY'
from pathlib import Path
needle = "include /etc/nginx/snippets/filemanager.conf;"
cands = list(Path("/etc/nginx/sites-enabled").glob("*")) + [
    Path("/etc/nginx/sites-available/default"),
    Path("/etc/nginx/nginx.conf"),
]
changed = False
for f in cands:
    if not f.is_file():
        continue
    t = f.read_text(encoding="utf-8", errors="ignore")
    if needle in t:
        print("already included in", f)
        changed = True
        break
    if "server" in t and "listen" in t:
        t2 = t.replace("server {", "server {\n    " + needle, 1)
        if t2 != t:
            f.write_text(t2, encoding="utf-8")
            print("inserted into", f)
            changed = True
            break
if not changed:
    print("WARN: 没能自动改 nginx，请手动把 include 加进 server{}")
PY

systemctl restart filemanager || true
nginx -t
systemctl reload nginx
sleep 1
echo "==== local checks ===="
curl -sS -m 5 -o /dev/null -w "8081 /      %{http_code}\n" http://127.0.0.1:8081/ || true
curl -sS -m 5 -o /dev/null -w "80   /fm/   %{http_code}\n" http://127.0.0.1/fm/ || true
curl -sS -m 5 -o /dev/null -w "80   /fm/api/list %{http_code}\n" "http://127.0.0.1/fm/api/list?path=" || true
echo
echo "请打开: http://$(hostname -I | awk '{print $1}')/filemanager.html"
echo "然后强制刷新 Ctrl+F5"
