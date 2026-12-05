#!/usr/bin/env python3
"""
/home/files 文件管理器（不占用 80 端口，不杀现有 nginx）

启动:
  python3 filemanager.py
  浏览器打开 http://服务器IP:8081/

可选口令:
  FILEMANAGER_TOKEN=abc123 python3 filemanager.py
"""

import cgi
import io
import json
import os
import shutil
import stat
import sys
import urllib.parse
from datetime import datetime
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path

ROOT = Path("/home/files").resolve()
PORT = int(os.environ.get("FILEMANAGER_PORT", "8081"))
TOKEN = os.environ.get("FILEMANAGER_TOKEN", "")
MAX_UPLOAD = 8 * 1024 * 1024 * 1024  # 8GB

HTML = r"""<!DOCTYPE html>
<html lang="zh-CN">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>文件管理</title>
<style>
:root{--bg:#0f1419;--panel:#1a2332;--line:#334155;--text:#e8eef6;--muted:#94a3b8;--accent:#38bdf8;--danger:#f87171}
*{box-sizing:border-box}
body{margin:0;font-family:"Segoe UI","PingFang SC","Microsoft YaHei",sans-serif;background:var(--bg);color:var(--text)}
header{padding:16px 20px;border-bottom:1px solid var(--line);background:#121a24;display:flex;flex-wrap:wrap;gap:10px;align-items:center}
h1{margin:0;font-size:18px}
.crumb a{color:var(--accent);text-decoration:none;margin-right:4px}
.toolbar{display:flex;flex-wrap:wrap;gap:8px;padding:12px 20px}
button,.btn{background:#0c4a6e;color:#fff;border:0;border-radius:8px;padding:8px 12px;cursor:pointer;font-size:13px}
button.danger{background:#7f1d1d}
button.ghost{background:var(--panel);border:1px solid var(--line)}
input[type=text],input[type=password]{background:#243044;color:var(--text);border:1px solid var(--line);border-radius:8px;padding:8px 10px}
#drop{margin:0 20px 12px;border:1px dashed var(--line);border-radius:10px;padding:18px;text-align:center;color:var(--muted)}
#drop.over{border-color:var(--accent);color:var(--accent)}
table{width:calc(100% - 40px);margin:0 20px 40px;border-collapse:collapse;background:var(--panel);border-radius:10px;overflow:hidden}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line);font-size:14px}
th{color:var(--muted);font-weight:600}
tr:hover td{background:#243044}
a.name{color:var(--text);text-decoration:none}
a.name.dir{color:var(--accent);font-weight:600}
.muted{color:var(--muted);font-size:12px}
#msg{padding:0 20px 8px;color:#fbbf24;min-height:20px}
</style>
</head>
<body>
<header>
  <h1>文件管理 /home/files</h1>
  <div class="crumb" id="crumb"></div>
  <span class="muted" id="stat"></span>
</header>
<div class="toolbar">
  <button onclick="mkdir()">新建文件夹</button>
  <button class="ghost" onclick="document.getElementById('file').click()">上传文件</button>
  <input id="file" type="file" multiple hidden>
  <input id="token" type="password" placeholder="口令(如已设置)" style="width:160px">
</div>
<div id="drop">把文件拖到这里上传</div>
<div id="msg"></div>
<table>
  <thead><tr><th>名称</th><th>大小</th><th>修改时间</th><th>操作</th></tr></thead>
  <tbody id="tb"></tbody>
</table>
<script>
let cur="";
const API = (location.port === "8081") ? "" : (location.protocol + "//" + location.hostname + ":8081");
const $ = id => document.getElementById(id);
function token(){return $("token").value.trim()}
function qs(p){const u=new URLSearchParams(p);if(token())u.set("token",token());return u.toString()}
function api(path, opt){
  opt=opt||{};
  if(opt.body instanceof FormData){if(token())opt.body.append("token",token());}
  return fetch(API+path+(path.includes("?")?"&":"?")+qs({}),opt).then(async r=>{
    const t=await r.text();
    let j; try{j=JSON.parse(t)}catch(e){throw new Error(t||r.status)}
    if(!r.ok||j.error) throw new Error(j.error||t);
    return j;
  });
}
function fmtSize(n){
  if(n==null) return "-";
  const u=["B","KB","MB","GB","TB"]; let i=0; n=+n;
  while(n>=1024&&i<u.length-1){n/=1024;i++}
  return n.toFixed(i?1:0)+" "+u[i];
}
function crumb(p){
  const parts=p?p.split("/").filter(Boolean):[];
  let html='<a href="#" onclick="go(\'\');return false;">/</a>';
  let acc="";
  parts.forEach(x=>{acc=acc?acc+"/"+x:x; const a=acc; html+=' / <a href="#" onclick="go(\''+a.replace(/'/g,"\\'")+'\');return false;">'+x+'</a>'});
  $("crumb").innerHTML=html;
}
function go(p){cur=p||""; load()}
function load(){
  api("/api/list?"+qs({path:cur})).then(d=>{
    crumb(d.path||"");
    $("stat").textContent=(d.items||[]).length+" 项";
    const tb=$("tb"); tb.innerHTML="";
    if(cur){
      const up=cur.split("/").slice(0,-1).join("/");
      tb.innerHTML+='<tr><td colspan="4"><a class="name dir" href="#" onclick="go(\''+up+'\');return false;">../ 上级</a></td></tr>';
    }
    (d.items||[]).forEach(it=>{
      const path=(cur?cur+"/":"")+it.name;
      const open=it.dir?('go(\''+path.replace(/'/g,"\\'")+'\')'):('dl(\''+path.replace(/'/g,"\\'")+'\')');
      tb.innerHTML+='<tr><td><a class="name '+(it.dir?"dir":"")+'" href="#" onclick="'+open+';return false;">'+(it.dir?"📁 ":"📄 ")+it.name+'</a></td><td>'+(it.dir?"-":fmtSize(it.size))+'</td><td class="muted">'+it.mtime+'</td><td><button class="ghost" onclick="renameItem(\''+it.name.replace(/'/g,"\\'")+'\')">改名</button> <button class="danger" onclick="delItem(\''+it.name.replace(/'/g,"\\'")+'\')">删除</button></td></tr>';
    });
  }).catch(e=>$("msg").textContent=e.message);
}
function mkdir(){
  const n=prompt("文件夹名"); if(!n) return;
  const fd=new FormData(); fd.append("path",cur); fd.append("name",n);
  api("/api/mkdir",{method:"POST",body:fd}).then(load).catch(e=>$("msg").textContent=e.message);
}
function renameItem(name){
  const n=prompt("新名称",name); if(!n||n===name) return;
  const fd=new FormData(); fd.append("path",cur); fd.append("old",name); fd.append("new",n);
  api("/api/rename",{method:"POST",body:fd}).then(load).catch(e=>$("msg").textContent=e.message);
}
function delItem(name){
  if(!confirm("确定删除 "+name+" ?")) return;
  const fd=new FormData(); fd.append("path",cur); fd.append("name",name);
  api("/api/delete",{method:"POST",body:fd}).then(load).catch(e=>$("msg").textContent=e.message);
}
function dl(path){location.href=API+"/api/download?"+qs({path:path})}
function uploadFiles(files){
  const fd=new FormData(); fd.append("path",cur);
  [...files].forEach(f=>fd.append("file",f,f.name));
  $("msg").textContent="上传中...";
  api("/api/upload",{method:"POST",body:fd}).then(()=>{$("msg").textContent="上传完成";load()}).catch(e=>$("msg").textContent=e.message);
}
$("file").onchange=e=>uploadFiles(e.target.files);
const drop=$("drop");
["dragenter","dragover"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.add("over")}));
["dragleave","drop"].forEach(ev=>drop.addEventListener(ev,e=>{e.preventDefault();drop.classList.remove("over")}));
drop.addEventListener("drop",e=>uploadFiles(e.dataTransfer.files));
load();
</script>
</body>
</html>
"""


def safe_join(rel: str) -> Path:
    rel = (rel or "").replace("\\", "/").lstrip("/")
    target = (ROOT / rel).resolve()
    if target != ROOT and ROOT not in target.parents:
        raise ValueError("非法路径")
    return target


def json_bytes(obj, code=200):
    data = json.dumps(obj, ensure_ascii=False).encode("utf-8")
    return code, "application/json; charset=utf-8", data


def check_token(handler, form=None):
    if not TOKEN:
        return True
    q = urllib.parse.parse_qs(urllib.parse.urlparse(handler.path).query)
    got = (q.get("token") or [""])[0]
    if form is not None:
        got = got or (form.getvalue("token") or "")
    if got != TOKEN:
        return False
    return True


class Handler(BaseHTTPRequestHandler):
    def handle_one_request(self):
        try:
            super().handle_one_request()
        except Exception as e:
            sys.stderr.write("request error: %s\n" % e)

    def _send(self, code, ctype, data, extra=None):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(data)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        if extra:
            for k, v in extra.items():
                self.send_header(k, v)
        self.end_headers()
        if data:
            self.wfile.write(data)

    def do_OPTIONS(self):
        self._send(204, "text/plain", b"")

    def _form(self):
        env = {
            "REQUEST_METHOD": "POST",
            "CONTENT_TYPE": self.headers.get("Content-Type", ""),
            "CONTENT_LENGTH": self.headers.get("Content-Length", "0"),
        }
        return cgi.FieldStorage(fp=self.rfile, headers=self.headers, environ=env, keep_blank_values=True)

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        q = urllib.parse.parse_qs(parsed.query)
        if path in ("/", "/index.html"):
            self._send(200, "text/html; charset=utf-8", HTML.encode("utf-8"))
            return
        if not check_token(self):
            self._send(*json_bytes({"error": "口令错误"}, 403))
            return
        if path == "/api/list":
            try:
                rel = (q.get("path") or [""])[0]
                target = safe_join(rel)
                if not target.exists():
                    self._send(*json_bytes({"error": "目录不存在"}, 404))
                    return
                if not target.is_dir():
                    self._send(*json_bytes({"error": "不是目录"}, 400))
                    return
                items = []
                for p in sorted(target.iterdir(), key=lambda x: (not x.is_dir(), x.name.lower())):
                    st = p.stat()
                    items.append({
                        "name": p.name,
                        "dir": p.is_dir(),
                        "size": None if p.is_dir() else st.st_size,
                        "mtime": datetime.fromtimestamp(st.st_mtime).strftime("%Y-%m-%d %H:%M"),
                    })
                rel_out = "" if target == ROOT else str(target.relative_to(ROOT)).replace("\\", "/")
                self._send(*json_bytes({"path": rel_out, "items": items}))
            except Exception as e:
                self._send(*json_bytes({"error": str(e)}, 400))
            return
        if path == "/api/download":
            try:
                target = safe_join((q.get("path") or [""])[0])
                if not target.is_file():
                    self._send(*json_bytes({"error": "文件不存在"}, 404))
                    return
                name = urllib.parse.quote(target.name)
                self.send_response(200)
                self.send_header("Content-Type", "application/octet-stream")
                self.send_header("Content-Length", str(target.stat().st_size))
                self.send_header("Content-Disposition", f"attachment; filename*=UTF-8''{name}")
                self.end_headers()
                with open(target, "rb") as f:
                    shutil.copyfileobj(f, self.wfile, 256 * 1024)
            except Exception as e:
                self._send(*json_bytes({"error": str(e)}, 400))
            return
        self._send(*json_bytes({"error": "not found"}, 404))

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        try:
            form = self._form()
        except Exception as e:
            self._send(*json_bytes({"error": "表单解析失败: " + str(e)}, 400))
            return
        if not check_token(self, form):
            self._send(*json_bytes({"error": "口令错误"}, 403))
            return
        try:
            if parsed.path == "/api/mkdir":
                dest = safe_join(form.getvalue("path") or "") / (form.getvalue("name") or "")
                dest = dest.resolve()
                if ROOT not in dest.parents and dest != ROOT:
                    raise ValueError("非法路径")
                dest.mkdir(parents=False, exist_ok=False)
                self._send(*json_bytes({"ok": True}))
                return
            if parsed.path == "/api/rename":
                folder = safe_join(form.getvalue("path") or "")
                src = (folder / (form.getvalue("old") or "")).resolve()
                dst = (folder / (form.getvalue("new") or "")).resolve()
                if ROOT not in src.parents or ROOT not in dst.parents:
                    raise ValueError("非法路径")
                src.rename(dst)
                self._send(*json_bytes({"ok": True}))
                return
            if parsed.path == "/api/delete":
                target = (safe_join(form.getvalue("path") or "") / (form.getvalue("name") or "")).resolve()
                if ROOT not in target.parents:
                    raise ValueError("非法路径")
                if target.is_dir():
                    shutil.rmtree(target)
                else:
                    target.unlink()
                self._send(*json_bytes({"ok": True}))
                return
            if parsed.path == "/api/upload":
                folder = safe_join(form.getvalue("path") or "")
                folder.mkdir(parents=True, exist_ok=True)
                files = form["file"] if "file" in form else []
                if not isinstance(files, list):
                    files = [files]
                for item in files:
                    if not getattr(item, "filename", None):
                        continue
                    name = os.path.basename(item.filename)
                    dest = (folder / name).resolve()
                    if ROOT not in dest.parents:
                        raise ValueError("非法路径")
                    with open(dest, "wb") as out:
                        shutil.copyfileobj(item.file, out, 256 * 1024)
                self._send(*json_bytes({"ok": True}))
                return
            self._send(*json_bytes({"error": "not found"}, 404))
        except FileExistsError:
            self._send(*json_bytes({"error": "已存在"}, 400))
        except Exception as e:
            self._send(*json_bytes({"error": str(e)}, 400))

    def log_message(self, fmt, *args):
        sys.stderr.write("[%s] %s\n" % (self.log_date_time_string(), fmt % args))


if __name__ == "__main__":
    ROOT.mkdir(parents=True, exist_ok=True)
    print("root :", ROOT)
    print("open : http://0.0.0.0:%s/" % PORT)
    if TOKEN:
        print("token: 已启用")
    ThreadingHTTPServer(("0.0.0.0", PORT), Handler).serve_forever()
