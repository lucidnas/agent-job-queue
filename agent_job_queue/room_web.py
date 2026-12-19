"""`aq room serve`: one local page for every project room. The owner reads along and posts (as the owner).

Listens on 127.0.0.1 only. Posts must be JSON from the page itself (Content-Type and Origin are checked), so
another website open in the same browser can't post in the owner's name.
"""
import html, json, os, plistlib, subprocess, sys
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from . import room as R

PAGE = """<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>aq rooms</title>
<style>
*{box-sizing:border-box}body{margin:0;font:15px/1.45 -apple-system,system-ui,sans-serif;background:#FAF6EE;color:#1C1A17;display:flex;height:100vh}
nav{width:230px;background:#1C1A17;color:#FAF6EE;overflow:auto;flex:none}nav h1{font-size:15px;margin:0;padding:14px 16px;color:#E8481C}
nav a{display:block;padding:8px 16px;color:#FAF6EE;text-decoration:none;font-size:14px}nav a.on{background:#3A352E}nav small{color:#9C9284;float:right}
section{flex:1;display:flex;flex-direction:column;min-width:0}header{padding:12px 18px;border-bottom:1px solid #E7E0D2;font-weight:700}
header span{font-weight:400;color:#857C70;font-size:13px;margin-left:8px}#log{flex:1;overflow:auto;padding:8px 18px}
.m{background:#fff;border:1px solid #E7E0D2;border-radius:12px;padding:9px 13px;margin:9px 0;white-space:pre-wrap;word-wrap:break-word;max-width:860px}
.m b{color:#E8481C}.m.owner{border-color:#1F8A5B}.m.owner b{color:#1F8A5B}.meta{font-size:12px;color:#857C70;margin-bottom:2px}
form{display:flex;gap:8px;padding:12px 18px;border-top:1px solid #E7E0D2}textarea{flex:1;font:inherit;padding:10px;border-radius:10px;border:1px solid #CFC6B6;height:58px;max-width:760px}
button{font:inherit;font-weight:700;border:0;border-radius:10px;background:#E8481C;color:#fff;padding:0 18px}
@media(max-width:700px){nav{display:none}body{display:block}section{height:100vh}}
</style>
<nav><h1>aq rooms</h1><div id="rooms"></div></nav>
<section><header id="h">pick a room</header><main id="log"></main>
<form id="f"><textarea id="t" placeholder="Message as __OWNER__ (Enter sends, Shift+Enter for a new line)"></textarea><button>Send</button></form></section>
<script>
let room=new URLSearchParams(location.search).get('room')||localStorage.aqRoom||'',last=0,timer;
const log=document.getElementById('log'),t=document.getElementById('t');
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
async function rooms(){const rs=await (await fetch('/rooms')).json();if(!room&&rs.length)pick(rs[0].room);
 document.getElementById('rooms').innerHTML=rs.map(r=>'<a href="?room='+encodeURIComponent(r.room)+'" class="'+(r.room===room?'on':'')+
 '" data-r="'+esc(r.room)+'">'+esc(r.room)+'<small>'+r.messages+'</small></a>').join('')||'<a>no rooms yet</a>';
 document.querySelectorAll('nav a[data-r]').forEach(a=>a.onclick=e=>{e.preventDefault();pick(a.dataset.r)})}
function pick(r){room=r;localStorage.aqRoom=r;last=0;log.innerHTML='';history.replaceState(null,'','?room='+encodeURIComponent(r));
 document.getElementById('h').innerHTML=esc(r)+'<span>local only</span>';clearTimeout(timer);poll();rooms()}
async function poll(){if(!room)return;try{const r=room,ms=await (await fetch('/messages?room='+encodeURIComponent(r)+'&since='+last)).json();
 if(r!==room)return;const bottom=log.scrollTop+log.clientHeight>=log.scrollHeight-40;
 for(const m of ms){last=m.id;const own=m.via==='web'||m.via==='owner',d=document.createElement('div');d.className='m'+(own?' owner':'');
  d.innerHTML='<div class="meta">#'+m.id+' · '+esc((m.ts||'').slice(0,16).replace('T',' '))+(m.agent&&m.agent!==m.from?' · '+esc(m.agent):'')+'</div><b>'+esc(m.from)+'</b>'+
  (own?' (owner)':'')+(m.to?' → '+esc(m.to):'')+'<br>'+esc(m.text);log.append(d)}
 if(ms.length&&bottom)log.scrollTop=log.scrollHeight}catch(e){}timer=setTimeout(poll,1500)}
t.onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();document.getElementById('f').requestSubmit()}};
document.getElementById('f').onsubmit=async e=>{e.preventDefault();if(!t.value.trim()||!room)return;
 const r=await fetch('/say',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({room,text:t.value})});
 if(r.ok)t.value='';else alert(await r.text())};
rooms();setInterval(rooms,15000);if(room)pick(room);
</script>"""


def serve(port=8765, host="127.0.0.1"):
    allowed = {f"http://127.0.0.1:{port}", f"http://localhost:{port}"}

    class H(BaseHTTPRequestHandler):
        def log_message(self, *a): pass

        def send(self, code, body, ctype="text/plain; charset=utf-8"):
            b = body.encode(); self.send_response(code); self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b))); self.send_header("Cache-Control", "no-store"); self.end_headers(); self.wfile.write(b)

        def do_GET(self):
            u = urlparse(self.path); q = parse_qs(u.query)
            try:
                if u.path == "/": return self.send(200, PAGE.replace("__OWNER__", html.escape(R.owner_name())), "text/html; charset=utf-8")
                if u.path == "/rooms": return self.send(200, json.dumps(R.rooms()), "application/json")
                if u.path == "/messages":
                    room = R.clean(q.get("room", [""])[0]); since = int(q.get("since", ["0"])[0] or 0)
                    return self.send(200, json.dumps(R.load(room, since), ensure_ascii=False), "application/json")
            except ValueError as e: return self.send(400, str(e))
            self.send(404, "not found")

        def do_POST(self):
            if urlparse(self.path).path != "/say": return self.send(404, "not found")
            origin = self.headers.get("Origin")
            if (origin and origin not in allowed) or not (self.headers.get("Content-Type") or "").startswith("application/json"):
                return self.send(403, "posts are only accepted from this page")
            try:
                d = json.loads(self.rfile.read(min(int(self.headers.get("Content-Length", 0)), 64000)))
                m = R.post(R.clean(d.get("room", "")), str(d.get("text", "")), agent=None, session="web", via="web", to=d.get("to"))
            except (ValueError, TypeError) as e: return self.send(400, str(e))
            self.send(200, json.dumps(m, ensure_ascii=False), "application/json")

    print(f"aq rooms on http://{host}:{port}  (messages in {R.ROOMS})", flush=True)
    ThreadingHTTPServer((host, port), H).serve_forever()


LABEL = "com.agent-job-queue.room-web"


def install(uninstall=False, port=8765):
    """macOS LaunchAgent that keeps `aq room serve` running (starts at login, restarts if it dies)."""
    from .state import HOME
    plist = Path.home() / "Library/LaunchAgents" / f"{LABEL}.plist"; dom = f"gui/{os.getuid()}"
    subprocess.run(["launchctl", "bootout", f"{dom}/{LABEL}"], capture_output=True)
    if uninstall:
        plist.unlink(missing_ok=True); return f"removed {plist}"
    pkg_parent = str(Path(__file__).resolve().parents[1]); HOME.mkdir(parents=True, exist_ok=True)
    plist.parent.mkdir(parents=True, exist_ok=True)
    plist.write_text(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": [sys.executable, "-m", "agent_job_queue", "room", "serve", "--port", str(port)],
        "RunAtLoad": True, "KeepAlive": True, "WorkingDirectory": pkg_parent,
        "EnvironmentVariables": {"AQ_HOME": str(HOME), "PYTHONPATH": pkg_parent, "PATH": "/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"},
        "StandardOutPath": str(HOME / "room-web.out"), "StandardErrorPath": str(HOME / "room-web.out"),
    }).decode())
    r = subprocess.run(["launchctl", "bootstrap", dom, str(plist)], capture_output=True, text=True)
    return f"room page installed: http://127.0.0.1:{port}" if r.returncode == 0 else f"wrote {plist} but launchctl said: {r.stderr.strip()}"
