#!/usr/bin/env python3
"""系统状态 + 下载进度后端，默认 8083。"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.parse
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path("/home/files").resolve()
WEB = Path("/home/webapp")
LOG_DIR = WEB / "logs"
PORT = int(os.environ.get("SYSBOARD_PORT", "8083"))
TOKEN = os.environ.get("SYSBOARD_TOKEN", "")
DL_NAMES = ("yt-dlp", "youtube-dl", "you-get", "ffmpeg", "download_jingling", "downloadVideo")

_last_files = {}


def json_bytes(obj, code=200):
    return code, "application/json; charset=utf-8", json.dumps(obj, ensure_ascii=False).encode("utf-8")


def check_token(handler):
    if not TOKEN:
        return True
    q = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
    return (q.get("token") or [""])[0] == TOKEN


def read_text(path):
    try:
        return Path(path).read_text(encoding="utf-8", errors="ignore").strip()
    except Exception:
        return ""


def sys_info():
    mem = {}
    for line in read_text("/proc/meminfo").splitlines():
        if ":" in line:
            k, v = line.split(":", 1)
            mem[k] = v.strip()

    def kb(name):
        return int(re.sub(r"[^0-9]", "", mem.get(name, "0") or "0") or 0)

    total, used_disk, free = shutil.disk_usage("/")
    files_total = files_used = files_free = 0
    try:
        files_total, files_used, files_free = shutil.disk_usage(str(ROOT))
    except Exception:
        pass
    load = os.getloadavg() if hasattr(os, "getloadavg") else (0, 0, 0)
    uptime_s = float((read_text("/proc/uptime").split() or ["0"])[0])
    boot = datetime.fromtimestamp(time.time() - uptime_s).strftime("%Y-%m-%d %H:%M:%S")
    units = {}
    for u in ("nginx", "filemanager", "sysboard"):
        try:
            r = subprocess.run(["systemctl", "is-active", u], capture_output=True, text=True, timeout=3)
            units[u] = (r.stdout or r.stderr or "").strip() or "unknown"
        except Exception:
            units[u] = "unknown"
    return {
        "hostname": os.uname().nodename,
        "now": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "boot_time": boot,
        "uptime_sec": int(uptime_s),
        "uptime": fmt_dur(uptime_s),
        "load": [round(x, 2) for x in load],
        "cpu_count": os.cpu_count() or 1,
        "mem_total_kb": kb("MemTotal"),
        "mem_avail_kb": kb("MemAvailable") or kb("MemFree"),
        "disk_total": total,
        "disk_used": used_disk,
        "disk_free": free,
        "files_total": files_total,
        "files_used": files_used,
        "files_free": files_free,
        "services": units,
    }


def fmt_dur(s):
    s = int(s)
    d, s = divmod(s, 86400)
    h, s = divmod(s, 3600)
    m, s = divmod(s, 60)
    if d:
        return "%d天 %d小时 %d分" % (d, h, m)
    return "%d小时 %d分 %d秒" % (h, m, s)


def list_procs():
    items = []
    proc = Path("/proc")
    for d in proc.iterdir():
        if not d.name.isdigit():
            continue
        try:
            cmd = (d / "cmdline").read_bytes().replace(b"\x00", b" ").decode("utf-8", "ignore").strip()
            if not cmd or not any(n in cmd for n in DL_NAMES):
                continue
            if "sysboard.py" in cmd:
                continue
            stat = (d / "stat").read_text().split()
            start = int(stat[21])
            hz = os.sysconf("SC_CLK_TCK") or 100
            up = float(read_text("/proc/uptime").split()[0])
            elapsed = max(0, up - start / hz)
            items.append({"pid": int(d.name), "cmd": cmd[:240], "elapsed": int(elapsed)})
        except Exception:
            continue
    return items


def recent_files():
    global _last_files
    now = time.time()
    out = []
    if ROOT.exists():
        for p in ROOT.rglob("*"):
            try:
                if not p.is_file():
                    continue
                st = p.stat()
                if now - st.st_mtime > 36 * 3600:
                    continue
                key = str(p)
                prev = _last_files.get(key)
                speed = 0
                if prev:
                    dt = now - prev[0]
                    if dt > 0:
                        speed = max(0, (st.st_size - prev[1]) / dt)
                _last_files[key] = (now, st.st_size)
                out.append({
                    "path": str(p.relative_to(ROOT)),
                    "size": st.st_size,
                    "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M:%S"),
                    "speed": int(speed),
                    "writing": speed > 1024 or (now - st.st_mtime) < 15,
                })
            except Exception:
                continue
    out.sort(key=lambda x: x["mtime"], reverse=True)
    return out[:80]


def recent_logs():
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    logs = []
    for p in sorted(WEB.glob("*.log")) + sorted(LOG_DIR.glob("*.log")):
        try:
            text = p.read_text(encoding="utf-8", errors="ignore")
            tail = "\n".join(text.splitlines()[-25:])
            logs.append({"name": p.name, "path": str(p), "tail": tail})
        except Exception:
            continue
    return logs[:12]


def start_download(url):
    url = (url or "").strip()
    if not re.match(r"^https?://", url):
        raise ValueError("只允许 http/https 链接")
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    ytdlp = shutil.which("yt-dlp") or str(Path.home() / ".local/bin/yt-dlp")
    if not Path(ytdlp).exists():
        ytdlp = shutil.which("python3")
        args = [ytdlp, "-m", "yt_dlp"]
    else:
        args = [ytdlp]
    log = LOG_DIR / ("dl_%s.log" % int(time.time()))
    outtmpl = str(ROOT / "%(title)s.%(ext)s")
    cmd = args + ["--newline", "--retries", "10", "-o", outtmpl, url]
    with open(log, "w", encoding="utf-8") as fp:
        fp.write("CMD %s\n" % " ".join(cmd))
        fp.flush()
        subprocess.Popen(cmd, stdout=fp, stderr=subprocess.STDOUT, cwd=str(ROOT), start_new_session=True)
    return {"ok": True, "log": str(log)}


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except Exception as e:
            sys.stderr.write("err %s\n" % e)

    def _send(self, code, ctype, data):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204, "text/plain", b"")

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", DASH.encode("utf-8"))
            return
        if not check_token(self):
            self._send(*json_bytes({"error": "口令错误"}, 403))
            return
        if path == "/api/sys":
            self._send(*json_bytes(sys_info()))
            return
        if path == "/api/downloads":
            self._send(*json_bytes({
                "procs": list_procs(),
                "files": recent_files(),
                "logs": recent_logs(),
            }))
            return
        self._send(*json_bytes({"error": "not found"}, 404))

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n) if n else b""
        if not check_token(self):
            self._send(*json_bytes({"error": "口令错误"}, 403))
            return
        if parsed.path == "/api/download":
            try:
                body = json.loads(raw.decode("utf-8") or "{}")
                self._send(*json_bytes(start_download(body.get("url", ""))))
            except Exception as e:
                self._send(*json_bytes({"error": str(e)}, 400))
            return
        self._send(*json_bytes({"error": "not found"}, 404))

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))


DASH = r"""<!DOCTYPE html>
<html lang="zh-CN"><head>
<meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>系统与下载</title>
<style>
:root{--bg:#0f1419;--panel:#1a2332;--line:#334155;--text:#e8eef6;--muted:#94a3b8;--accent:#38bdf8;--ok:#34d399;--bad:#f87171}
*{box-sizing:border-box}body{margin:0;font-family:"Segoe UI","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text)}
header{padding:16px 20px;border-bottom:1px solid var(--line);background:#121a24}
h1{margin:0 0 6px;font-size:20px}.muted{color:var(--muted);font-size:13px}
.tabs{display:flex;gap:8px;padding:12px 20px}
.tabs button{background:var(--panel);color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 12px;cursor:pointer}
.tabs button.on{background:#0c4a6e;border-color:var(--accent)}
main{padding:0 20px 40px;max-width:1100px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(220px,1fr));gap:12px}
.card{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px}
.card b{display:block;color:var(--accent);font-size:12px;margin-bottom:6px}
.ok{color:var(--ok)}.bad{color:var(--bad)}
table{width:100%;border-collapse:collapse;background:var(--panel);border-radius:10px;overflow:hidden;margin-top:12px}
th,td{padding:8px 10px;border-bottom:1px solid var(--line);text-align:left;font-size:13px;word-break:break-all}
input,textarea{width:100%;background:#243044;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px}
button.go{margin-top:8px;background:#0369a1;color:#fff;border:0;border-radius:8px;padding:8px 12px;cursor:pointer}
pre{background:#0b1220;padding:10px;border-radius:8px;white-space:pre-wrap;max-height:220px;overflow:auto;color:#cbd5e1}
.bar{height:8px;background:#0b1220;border-radius:99px;overflow:hidden;margin-top:6px}
.bar i{display:block;height:100%;background:var(--accent)}
</style></head><body>
<header><h1>系统状态 / 下载进度</h1><div class="muted" id="top"></div></header>
<div class="tabs">
<button class="on" onclick="tab('sys',this)">开机状态</button>
<button onclick="tab('dl',this)">下载进度</button>
</div>
<main>
<section id="sys">
  <div class="grid" id="cards"></div>
  <table><thead><tr><th>服务</th><th>状态</th></tr></thead><tbody id="sv"></tbody></table>
</section>
<section id="dl" style="display:none">
  <div class="card">
    <b>提交下载（yt-dlp）</b>
    <input id="url" placeholder="https://...">
    <button class="go" onclick="startDl()">开始下载</button>
    <div class="muted" id="dlmsg"></div>
  </div>
  <h3>正在运行的进程</h3>
  <table><thead><tr><th>PID</th><th>已运行</th><th>命令</th></tr></thead><tbody id="procs"></tbody></table>
  <h3>最近变化的文件</h3>
  <table><thead><tr><th>文件</th><th>大小</th><th>速度</th><th>时间</th></tr></thead><tbody id="files"></tbody></table>
  <h3>日志尾部</h3>
  <div id="logs"></div>
</section>
</main>
<script>
const API = (location.port === "8083") ? "" : "/board";
const $ = id => document.getElementById(id);
function fmt(n){if(n==null)return"-";const u=["B","KB","MB","GB","TB"];let i=0;n=+n;while(n>=1024&&i<u.length-1){n/=1024;i++}return n.toFixed(i?1:0)+" "+u[i]}
function pct(a,b){return b?Math.min(100,Math.round(a*100/b)):0}
function tab(id,btn){document.querySelectorAll(".tabs button").forEach(b=>b.classList.remove("on"));btn.classList.add("on");$("sys").style.display=id==="sys"?"":"none";$("dl").style.display=id==="dl"?"":"none"}
function loadSys(){
  fetch(API+"/api/sys",{cache:"no-store"}).then(r=>r.json()).then(d=>{
    $("top").textContent=d.hostname+"  现在 "+d.now+"  开机 "+d.boot_time+"  已运行 "+d.uptime;
    const memUsed=d.mem_total_kb-d.mem_avail_kb;
    $("cards").innerHTML=[
      ["负载", d.load.join(" / ") + "  ("+d.cpu_count+"核)"],
      ["内存", fmt(memUsed*1024)+" / "+fmt(d.mem_total_kb*1024), pct(memUsed,d.mem_total_kb)],
      ["系统盘", fmt(d.disk_used)+" / "+fmt(d.disk_total), pct(d.disk_used,d.disk_total)],
      ["/home/files", fmt(d.files_used)+" / "+fmt(d.files_total), pct(d.files_used,d.files_total)]
    ].map(x=>'<div class="card"><b>'+x[0]+'</b>'+x[1]+(x[2]!=null?'<div class="bar"><i style="width:'+x[2]+'%"></i></div><div class="muted">'+x[2]+'%</div>':'')+'</div>').join("");
    $("sv").innerHTML=Object.entries(d.services||{}).map(([k,v])=>'<tr><td>'+k+'</td><td class="'+(v==="active"?"ok":"bad")+'">'+v+'</td></tr>').join("");
  }).catch(e=>$("top").textContent="状态接口失败: "+e);
}
function loadDl(){
  fetch(API+"/api/downloads",{cache:"no-store"}).then(r=>r.json()).then(d=>{
    $("procs").innerHTML=(d.procs||[]).map(p=>'<tr><td>'+p.pid+'</td><td>'+p.elapsed+'s</td><td>'+p.cmd+'</td></tr>').join("")||'<tr><td colspan="3" class="muted">没有下载进程</td></tr>';
    $("files").innerHTML=(d.files||[]).map(f=>'<tr><td>'+(f.writing?"● ":"")+f.path+'</td><td>'+fmt(f.size)+'</td><td>'+(f.speed?fmt(f.speed)+"/s":"-")+'</td><td>'+f.mtime+'</td></tr>').join("")||'<tr><td colspan="4" class="muted">暂无最近文件</td></tr>';
    $("logs").innerHTML=(d.logs||[]).map(l=>'<div class="card"><b>'+l.name+'</b><pre>'+(l.tail||"").replace(/[<>]/g,"")+'</pre></div>').join()||'<div class="muted">没有日志</div>';
  }).catch(e=>$("dlmsg").textContent="下载接口失败: "+e);
}
function startDl(){
  const url=$("url").value.trim(); if(!url) return;
  fetch(API+"/api/download",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({url})})
    .then(r=>r.json()).then(d=>{if(d.error)throw new Error(d.error);$("dlmsg").textContent="已启动，日志 "+d.log;loadDl()}).catch(e=>$("dlmsg").textContent=e.message);
}
loadSys(); loadDl();
setInterval(loadSys, 5000);
setInterval(loadDl, 3000);
</script></body></html>
"""


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    LOG_DIR.mkdir(parents=True, exist_ok=True)
    print("open http://0.0.0.0:%s/" % PORT)
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
