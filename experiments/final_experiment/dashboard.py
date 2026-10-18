"""Live-Dashboard fuer das finale Experiment (Abschnitt 14). Nur lesend.

Liest ausschliesslich progress.json des Run-Verzeichnisses und beeinflusst den
Lauf nie. Lokale Web-Seite mit Auto-Refresh (alle 3 s).

Aufruf:
  lokal:
    python experiments/final_experiment/dashboard.py --run <run_dir>
    python experiments/final_experiment/dashboard.py --latest --mode=mock
  Lauf auf dem CIP-Cluster (progress.json wird per ssh gelesen, auf dem
  Cluster wird nichts gestartet; braucht den SSH-Host-Alias, z.B. "cip"):
    python experiments/final_experiment/dashboard.py --remote=cip --latest --mode=smoke
    python experiments/final_experiment/dashboard.py --remote=cip --run=<pfad auf dem cluster>
Oeffnen: http://127.0.0.1:5000  (bindet nur an 127.0.0.1)
"""
import argparse
import json
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

from flask import Flask, Response, jsonify

ROOT = Path(__file__).resolve().parent.parent.parent
MODE_DIRS = {"main": "final_experiment", "smoke": "final_experiment_smoke",
             "mock": "final_experiment_mock"}
REMOTE_REPO = "~/paper-flowfreeQUBO"


def ssh_exe():
    win = Path(r"C:\Windows\System32\OpenSSH\ssh.exe")
    return str(win) if win.exists() else (shutil.which("ssh") or "ssh")


class Source:
    def __init__(self, args):
        self.remote = args.remote
        self.mode = args.mode
        self.run = args.run
        self.latest = args.latest
        self._cache = (0.0, None)

    def _ssh(self, cmd):
        out = subprocess.run([ssh_exe(), "-o", "BatchMode=yes", "-o",
                              "ConnectTimeout=10", self.remote, cmd],
                             capture_output=True, text=True, timeout=20)
        if out.returncode != 0:
            raise RuntimeError(out.stderr.strip() or "ssh fehlgeschlagen")
        return out.stdout

    def run_dir(self):
        if self.run and not self.latest:
            return self.run
        base = f"{REMOTE_REPO}/results/{MODE_DIRS[self.mode]}"
        if self.remote:
            dirs = self._ssh(f"ls -1d {base}/*/ 2>/dev/null | sort | tail -1").strip()
            return dirs.rstrip("/") or None
        local = sorted((ROOT / "results" / MODE_DIRS[self.mode]).glob("*/"))
        return str(local[-1]) if local else None

    def progress(self):
        t, val = self._cache
        if time.time() - t < 2.5 and val is not None:
            return val
        rd = self.run_dir()
        if not rd:
            val = {"error": "kein Run-Verzeichnis gefunden"}
        else:
            try:
                if self.remote:
                    txt = self._ssh(f"cat {rd}/progress.json")
                else:
                    txt = Path(rd, "progress.json").read_text(encoding="utf-8")
                val = json.loads(txt)
                val["_source"] = f"{self.remote + ':' if self.remote else ''}{rd}"
            except Exception as e:
                val = {"error": f"{type(e).__name__}: {e}", "_source": rd}
        self._cache = (time.time(), val)
        return val


PAGE = r"""<!doctype html>
<html lang="de"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Final Experiment Live</title>
<style>
:root{--bg:#f6f7f9;--card:#fff;--fg:#1d2330;--mute:#667085;--line:#e3e6eb;
--ok:#1a7f37;--warn:#b54708;--bad:#c4320a;--acc:#3557d6}
@media (prefers-color-scheme:dark){:root{--bg:#12151b;--card:#1b2029;--fg:#e6e9ef;
--mute:#98a2b3;--line:#2b3240;--ok:#4ac26b;--warn:#f79009;--bad:#f97066;--acc:#7c9cff}}
body{margin:0;background:var(--bg);color:var(--fg);font:14px/1.45 system-ui,sans-serif}
header{padding:14px 16px;border-bottom:1px solid var(--line);display:flex;gap:12px;
flex-wrap:wrap;align-items:baseline}
h1{font-size:18px;margin:0}.src{color:var(--mute);font-size:12px;word-break:break-all}
main{display:grid;gap:12px;padding:12px 16px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
.card{background:var(--card);border:1px solid var(--line);border-radius:8px;padding:12px}
.card h2{font-size:13px;text-transform:uppercase;letter-spacing:.04em;color:var(--mute);margin:0 0 8px}
.big{font-size:22px;font-weight:600}.mute{color:var(--mute)}
.bar{height:8px;background:var(--line);border-radius:4px;overflow:hidden;margin:6px 0}
.bar>div{height:100%;background:var(--acc)}
table{width:100%;border-collapse:collapse}td,th{padding:3px 4px;border-bottom:1px solid var(--line);text-align:left}
.status-running{color:var(--acc)}.status-finished{color:var(--ok)}
.status-bug,.status-crashed,.status-data_abort,.status-budget_abort{color:var(--bad)}
.status-interrupted,.status-budget_stop{color:var(--warn)}
.grid{display:inline-grid;gap:2px;margin-top:6px}.grid div{width:22px;height:22px;border-radius:3px;
font-size:10px;display:flex;align-items:center;justify-content:center;color:#000}
ul{margin:0;padding-left:18px;max-height:220px;overflow:auto}li{margin:2px 0}
</style></head><body>
<header><h1>Final Experiment</h1><span id="status" class="big"></span>
<span class="src" id="src"></span></header>
<main>
<section class="card"><h2>Fortschritt</h2><div id="prog"></div></section>
<section class="card"><h2>QPU-Budget</h2><div id="qpu"></div></section>
<section class="card"><h2>Arme</h2><div id="arms"></div></section>
<section class="card"><h2>Letzter Run</h2><div id="last"></div></section>
<section class="card"><h2>Fehler / BUG</h2><div id="errors"></div></section>
<section class="card"><h2>Warnungen</h2><div id="warnings"></div></section>
</main>
<script>
const esc=s=>String(s??"").replace(/[&<>"]/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;"}[c]));
const fmt=s=>s==null?"-":(s<120?s.toFixed(0)+" s":(s/60).toFixed(1)+" min");
function board(b,colors){if(!b)return"";const w=b[0].length;
 let h=`<div class="grid" style="grid-template-columns:repeat(${w},22px)">`;
 for(const row of b)for(const c of row){const col=(c==null||c<0)?"#9aa3b2":(colors&&colors[c])||"#ccc";
  h+=`<div style="background:${col}">${c==null?"":c}</div>`}return h+"</div>"}
async function tick(){let p;try{p=await (await fetch("/api/progress")).json()}catch(e){return}
 document.getElementById("src").textContent=p._source||"";
 const st=document.getElementById("status");st.textContent=p.error?"Fehler":(p.status||"");
 st.className="big status-"+(p.status||"");
 if(p.error){document.getElementById("prog").innerHTML=`<span class="mute">${esc(p.error)}</span>`;return}
 const c=p.counts||{},pct=c.total?100*c.done/c.total:0,cur=p.current||{};
 document.getElementById("prog").innerHTML=`<div>Modus <b>${esc(p.mode)}</b>, Phase <b>${esc(p.phase)}</b></div>
  <div class="bar"><div style="width:${pct}%"></div></div>
  <div>${c.done??0} / ${c.total??"?"} &middot; ETA ${fmt(p.eta_s)}</div>
  <div class="mute">aktuell: ${esc(cur.arm||"")} ${esc(cur.instance||"")} ${cur.annealing_time_us!=null?"T="+cur.annealing_time_us+" µs":""} ${cur.run_index!=null?"run "+cur.run_index:""}</div>
  <div class="mute">fertig: ${esc((p.phases_done||[]).join(", "))}</div>
  <div class="mute">gestartet ${esc(p.started)} &middot; aktualisiert ${esc(p.updated)}</div>`;
 const q=p.qpu||{};document.getElementById("qpu").innerHTML=`<table>
  <tr><td>verbraucht (dieser Lauf)</td><td>${q.consumed_this_run_s!=null?q.consumed_this_run_s.toFixed(1)+" s":"-"}</td></tr>
  <tr><td>Schaetzung (Dry Run)</td><td>${q.estimate_s!=null?q.estimate_s.toFixed(1)+" s":"-"}</td></tr>
  <tr><td>verbleibend bei Start</td><td>${q.remaining_s!=null?q.remaining_s.toFixed(0)+" s":"-"}</td></tr></table>`;
 let a="<table><tr><th>Arm</th><th>fertig</th><th>geloest</th><th>CEGAR</th><th>n.e.</th><th>Fehler</th></tr>";
 for(const [k,v] of Object.entries(p.arms||{}))a+=`<tr><td>${k}</td><td>${v.done}/${v.total}</td>
  <td>${v.solved} (${v.done?(100*v.solved/v.done).toFixed(0):0}%)</td><td>${v.cegar_triggers}</td>
  <td>${v.not_embeddable}</td><td>${v.errors}</td></tr>`;
 document.getElementById("arms").innerHTML=a+"</table>";
 const l=p.last||{};document.getElementById("last").innerHTML=l.instance?`<div><b>${esc(l.arm)}</b> ${esc(l.instance)}${l.annealing_time_us!=null?" T="+l.annealing_time_us+" µs":""} run ${l.run_index}: <b>${esc(l.status)}</b></div>
  <div class="mute">E_best ${l.E_best??"-"} / E_min ${l.E_min??"-"} &middot; p_gs ${l.p_gs!=null?l.p_gs.toFixed(3):"-"} &middot; Iterationen ${l.iterations??"-"}</div>
  ${board(l.board,l.colors)}${(l.violations||[]).length?`<ul>${l.violations.slice(0,12).map(v=>`<li>${esc(v)}</li>`).join("")}</ul>`:""}
  ${l.error?`<div class="status-bug">${esc(l.error)}</div>`:""}`:'<span class="mute">noch kein Run</span>';
 const er=(p.errors||[]).slice().reverse();let eh=p.bug?`<div class="status-bug"><b>BUG:</b> ${esc(p.bug.message)} (${esc(p.bug.file)})</div>`:"";
 eh+=er.length?`<ul>${er.map(e=>`<li><span class="mute">${esc(e.time)}</span> ${esc(e.msg)}</li>`).join("")}</ul>`:'<span class="mute">keine</span>';
 document.getElementById("errors").innerHTML=eh;
 const wr=(p.warnings||[]).slice().reverse();document.getElementById("warnings").innerHTML=wr.length?
  `<ul>${wr.map(e=>`<li>${esc(e.msg)}</li>`).join("")}</ul>`:'<span class="mute">keine</span>'}
tick();setInterval(tick,3000);
</script></body></html>"""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--run", default=None)
    ap.add_argument("--latest", action="store_true")
    ap.add_argument("--mode", default="smoke", choices=list(MODE_DIRS))
    ap.add_argument("--remote", default=None, help="SSH-Host-Alias, z.B. cip")
    ap.add_argument("--port", type=int, default=5000)
    args = ap.parse_args()
    if not args.run and not args.latest:
        sys.exit("--run <dir> oder --latest angeben")
    src = Source(args)
    app = Flask(__name__)

    @app.get("/")
    def index():
        return Response(PAGE, mimetype="text/html")

    @app.get("/api/progress")
    def api():
        return jsonify(src.progress())

    print(f"Dashboard: http://127.0.0.1:{args.port}  (Quelle: "
          f"{args.remote + ':' if args.remote else ''}{args.run or 'latest ' + args.mode})")
    os.environ.setdefault("FLASK_ENV", "production")
    app.run(host="127.0.0.1", port=args.port, debug=False, threaded=True)


if __name__ == "__main__":
    main()
