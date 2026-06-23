"use strict";
const U = 10, SVGNS = "http://www.w3.org/2000/svg";
const PALETTE = ["#F54242","#4287F5","#42F54E","#F5A742","#C342F5",
                 "#42F5E0","#F542A1","#9BF542","#4248F5","#F5E142"];
const $ = s => document.querySelector(s);
let STATE = {has_token:false, examples:[], user:[], defaults:{}, cache:{}};
let SELECTED = null, SOLVER = "sa";
let ED = {w:4, h:4, color:0, endpoints:[]};

function el(tag, attrs){const e=document.createElementNS(SVGNS,tag);
  for(const k in attrs) e.setAttribute(k, attrs[k]); return e;}

// ---------- grid drawing ----------
function drawGrid(svg, inst, opts={}){
  const w=inst.width, h=inst.height;
  svg.setAttribute("viewBox", `0 0 ${w*U} ${h*U}`);
  svg.innerHTML="";
  // cells
  for(let y=0;y<h;y++)for(let x=0;x<w;x++){
    svg.appendChild(el("rect",{x:x*U+.4,y:y*U+.4,width:U-.8,height:U-.8,
      rx:1.4,fill:"#0c0e15",stroke:"#222838","stroke-width":.3}));
  }
  // solution paths
  if(opts.paths){
    for(const p of opts.paths){
      for(const c of p.cells) // tint
        svg.appendChild(el("rect",{x:c.x*U+.4,y:c.y*U+.4,width:U-.8,height:U-.8,
          rx:1.4,fill:p.hex,opacity:.18}));
      if(p.cells.length>1){
        const pts=p.cells.map(c=>`${c.x*U+U/2},${c.y*U+U/2}`).join(" ");
        const pl=el("polyline",{points:pts,fill:"none",stroke:p.hex,
          "stroke-width":U*0.46,"stroke-linecap":"round","stroke-linejoin":"round"});
        if(opts.animate) pl.classList.add("anim-path");
        svg.appendChild(pl);
      }
    }
  }
  // endpoints
  for(const e of inst.endpoints){
    svg.appendChild(el("circle",{cx:e.x*U+U/2,cy:e.y*U+U/2,r:U*0.33,
      fill:inst.colors[e.color],stroke:"#0c0e15","stroke-width":.6}));
  }
  return svg;
}

// ---------- client-side path ordering ----------
function orderPaths(inst, cells){
  const sol={}; cells.forEach(c=>sol[c.x+","+c.y]=c.color);
  const ends={}; inst.endpoints.forEach(e=>{(ends[e.color]=ends[e.color]||[]).push([e.x,e.y]);});
  const nb=(x,y)=>[[1,0],[-1,0],[0,1],[0,-1]].map(([dx,dy])=>[x+dx,y+dy])
    .filter(([a,b])=>a>=0&&a<inst.width&&b>=0&&b<inst.height);
  const out=[];
  for(let col=0;col<inst.num_colors;col++){
    if(!ends[col]||ends[col].length!==2) continue;
    let [start,goal]=ends[col], order=[start], seen=new Set([start.join()]), cur=start;
    while(cur.join()!==goal.join()){
      let nx=nb(cur[0],cur[1]).find(([a,b])=>!seen.has(a+","+b)&&sol[a+","+b]===col);
      if(!nx) break; order.push(nx); seen.add(nx.join()); cur=nx;
    }
    out.push({color:col,hex:inst.colors[col],cells:order.map(([x,y])=>({x,y}))});
  }
  return out;
}

// ---------- editor ----------
function buildSizeSel(){
  const s=$("#sizeSel");
  for(let n=3;n<=10;n++) s.add(new Option(`${n}×${n}`, n));
  s.value=4; s.onchange=()=>{ED.w=ED.h=+s.value; ED.endpoints=[]; renderEditor();};
}
function buildPalette(){
  const p=$("#palette"); p.innerHTML="";
  PALETTE.forEach((hex,i)=>{
    const d=document.createElement("div");
    d.className="swatch"+(i===ED.color?" sel":""); d.style.background=hex;
    d.onclick=()=>{ED.color=i; buildPalette();};
    p.appendChild(d);
  });
}
function renderEditor(){
  const inst={width:ED.w,height:ED.h,num_colors:PALETTE.length,colors:PALETTE,
    endpoints:ED.endpoints};
  const svg=drawGrid($("#editorsvg"), inst);
  // overlay clickable cells
  for(let y=0;y<ED.h;y++)for(let x=0;x<ED.w;x++){
    const r=el("rect",{x:x*U,y:y*U,width:U,height:U,fill:"transparent",
      style:"cursor:pointer"});
    r.onclick=()=>cellClick(x,y); svg.appendChild(r);
  }
}
function cellClick(x,y){
  const i=ED.endpoints.findIndex(e=>e.x===x&&e.y===y);
  if(i>=0){ED.endpoints.splice(i,1); return renderEditor();}
  if(ED.endpoints.filter(e=>e.color===ED.color).length>=2){
    msg("#editorMsg","warn","Each color can only have two endpoints."); return;}
  ED.endpoints.push({x,y,color:ED.color}); msg("#editorMsg","",""); renderEditor();
}
async function saveInstance(){
  msg("#editorMsg","","Validating with the SAT solver…");
  const r=await fetch("/api/create",{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({width:ED.w,height:ED.h,colors:PALETTE,endpoints:ED.endpoints})});
  const j=await r.json();
  if(!j.ok){msg("#editorMsg","bad",j.error||"Could not save."); return;}
  msg("#editorMsg","ok","Saved – valid Flow-Free puzzle ✔");
  await loadState(); selectInstance(STATE.user.find(u=>u.path===j.path)||j);
}

// ---------- instance list ----------
function instCard(inst){
  const d=document.createElement("div");
  d.className="inst"+(SELECTED&&SELECTED.path===inst.path?" sel":"");
  d.innerHTML=`<span>${inst.name}</span><span class="tag">${inst.num_colors} colors</span>`;
  d.onclick=()=>selectInstance(inst); return d;
}
function renderLists(){
  const ex=$("#exampleList"); ex.innerHTML="";
  STATE.examples.forEach(i=>ex.appendChild(instCard(i)));
  const us=$("#userList"); us.innerHTML="";
  if(!STATE.user.length) us.innerHTML='<p class="hint">none yet</p>';
  STATE.user.forEach(i=>us.appendChild(instCard(i)));
}
function selectInstance(inst){
  SELECTED=inst; renderLists();
  $("#selName").textContent=inst.name;
  drawGrid($("#selsvg"), inst);
  $("#verdict").textContent=""; $("#metrics").innerHTML="";
  $("#resultsvg").innerHTML="";
  updateSolveState();
}

// ---------- settings ----------
function applyDefaults(){
  const enc=$("#encSel").value, d=STATE.defaults[enc]||{};
  $("#runsInp").value=d.num_runs; $("#saReads").value=d.sa_reads;
  $("#saSweeps").value=d.sa_sweeps; $("#qaReads").value=d.qa_reads;
  $("#csInp").value=d.cs; $("#filterChk").checked=true;
}
function settingsDefault(){
  const enc=$("#encSel").value, d=STATE.defaults[enc]||{};
  return $("#filterChk").checked && +$("#runsInp").value===d.num_runs
    && +$("#saReads").value===d.sa_reads && +$("#saSweeps").value===d.sa_sweeps
    && +$("#qaReads").value===d.qa_reads && +$("#csInp").value===d.cs;
}
function qaAllowed(){
  if(!SELECTED) return false;
  if(STATE.has_token) return true;                       // live QA
  const key=SELECTED.id+"|"+$("#encSel").value;
  return SELECTED.kind==="example" && STATE.cache[key] && settingsDefault();
}
function updateSolveState(){
  $("#saOnly").classList.toggle("hidden", SOLVER!=="sa");
  $("#qaOnly").classList.toggle("hidden", SOLVER!=="qa");
  let ok=!!SELECTED, note="";
  if(SOLVER==="qa"){
    if(!STATE.has_token && !(SELECTED&&SELECTED.qa_embeddable)) {ok=false;
      note="QA can only embed grids up to 7×7 on the QPU.";}
    else if(!qaAllowed()){ok=false;
      note=STATE.has_token?"":"Live QA needs a D-Wave token. Without one, QA is "+
        "available only on the example instances at default settings.";}
    else if(!STATE.has_token) note="Showing a cached QA result (no token).";
  }
  $("#solveBtn").disabled=!ok;
  msg("#qaNote", ok?"warn":"bad", note);
}

// ---------- solve / SSE ----------
let ES=null, RUNSTEP=null, RUNAGG=null;
function step(cls, icon, title, meta){
  const d=document.createElement("div"); d.className="step "+(cls||"");
  d.innerHTML=`<div class="ic">${icon}</div><div class="t"><b>${title}</b>`+
    (meta?`<div class="meta">${meta}</div>`:"")+`</div>`;
  $("#steps").appendChild(d); $("#steps").scrollTop=1e9; return d;
}
function solve(){
  if(ES) ES.close();
  $("#steps").innerHTML=""; RUNSTEP=null; RUNAGG={valid:0,n:0,best:Infinity};
  $("#verdict").textContent=""; $("#metrics").innerHTML=""; $("#resultsvg").innerHTML="";
  const p=new URLSearchParams({path:SELECTED.path, solver:SOLVER,
    instance_id:SELECTED.id||"", encoding:$("#encSel").value,
    filter:$("#filterChk").checked});
  if(!settingsDefault()){
    p.set("num_runs",$("#runsInp").value);
    p.set("sa_reads",$("#saReads").value); p.set("sa_sweeps",$("#saSweeps").value);
    p.set("qa_reads",$("#qaReads").value); p.set("cs",$("#csInp").value);
  }
  step("run",'<div class="spin"></div>',"Starting…","");
  ES=new EventSource("/api/solve_stream?"+p.toString());
  ES.onmessage=e=>handle(JSON.parse(e.data));
  ES.onerror=()=>{if(ES) ES.close();};
}
function handle(e){
  switch(e.stage){
    case "start":
      $("#steps").lastChild.remove();
      step("ok","✓",`Loaded ${e.size} · ${e.num_colors} colors`,
        `${e.solver.toUpperCase()} · ${e.encoding} encoding`); break;
    case "preprocessing":
      step("ok","⛂", e.used?"Preprocessing applied":"Preprocessing skipped",
        e.used?`${e.vars_before} → ${e.vars_after} variables (−${e.reduction}%)`:""); break;
    case "qubo":
      step("ok","Σ","QUBO built",
        `${e.variables} variables · ${e.quadratic} couplings · ${e.aux} aux`); break;
    case "embedding_search":
      RUNSTEP=step("run",'<div class="spin"></div>',"Searching QPU embedding…",""); break;
    case "embedding":
      if(RUNSTEP){RUNSTEP.className="step ok";
        RUNSTEP.querySelector(".ic").textContent="◉";
        RUNSTEP.querySelector("b").textContent="Embedded on QPU";
        RUNSTEP.querySelector(".meta")?.remove();
        RUNSTEP.querySelector(".t").insertAdjacentHTML("beforeend",
          `<div class="meta">${e.physical_qubits} qubits · max chain ${e.max_chain_length}</div>`);}
      RUNSTEP=null; break;
    case "run":
      RUNAGG.n=e.index; if(e.valid)RUNAGG.valid++;
      RUNAGG.best=Math.min(RUNAGG.best, e.energy);
      if(!RUNSTEP) RUNSTEP=step("run",'<div class="spin"></div>',"Sampling…","");
      RUNSTEP.querySelector("b").textContent=`Sampling (${e.index}/${e.total})`;
      let m=RUNSTEP.querySelector(".meta")||(()=>{const d=document.createElement("div");
        d.className="meta"; RUNSTEP.querySelector(".t").appendChild(d); return d;})();
      m.textContent=`valid ${RUNAGG.valid}/${e.index} · best E=${RUNAGG.best}`+
        (e.cegar_iter?` · CEGAR ${e.cegar_iter}`:"");
      break;
    case "cached_note":
      step("ok","💾","Cached QA result","no token – replayed from a stored run"); break;
    case "error":
      if(ES)ES.close();
      if(RUNSTEP){RUNSTEP.className="step bad";RUNSTEP.querySelector(".ic").textContent="!";}
      step("bad","✕","Stopped", e.reason); break;
    case "solved":
      if(ES)ES.close();
      if(RUNSTEP){RUNSTEP.className="step ok";RUNSTEP.querySelector(".ic").textContent="✓";}
      step("ok","✓","Done","verified against the Flow-Free rules");
      renderResult(e); break;
  }
}
function renderResult(e){
  const m=e.metrics||{};
  const solved = e.solved!==undefined ? e.solved : m.valid;
  $("#verdict").className="verdict "+(solved?"ok":"bad");
  $("#verdict").textContent=solved?"Solved ✔":"Not solved";
  if(e.solution&&e.solution.length){
    drawGrid($("#resultsvg"), SELECTED, {paths:orderPaths(SELECTED, e.solution)});
  }
  const rows=[];
  const add=(k,v)=>{if(v!==undefined&&v!==null)rows.push([k,v]);};
  if(e.solver==="sat"){
    add("Solver","SAT (Glucose3 + CEGAR)"); add("Valid", m.valid?"yes":"no");
    add("Wall time", m.wall_seconds+" s");
  }else{
    add("Success rate",(m.success_rate*100).toFixed(0)+"%  ("+m.valid_runs+"/"+m.total_runs+")");
    add("Best energy", m.best_energy); add("Theoretical min", m.theoretical_min_energy);
    add("ARPD", m.arpd_percent!=null?m.arpd_percent+" %":null);
    add("p_gs (read-level)", m.p_gs_read_level);
    add("TTS₉₉ (wall)", m.tts_99_wall_seconds!=null?m.tts_99_wall_seconds.toFixed(2)+" s":"–");
    add("Mean violations", m.mean_violations);
    add("Physical qubits", m.physical_qubits); add("Max chain length", m.max_chain_length);
    add("Chain-break", m.mean_chain_break_percent!=null?m.mean_chain_break_percent+" %":null);
    add("QPU time", m.total_qpu_seconds!=null?m.total_qpu_seconds+" s":null);
  }
  $("#metrics").innerHTML=rows.map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join("");
}

// ---------- looping animation ----------
async function startAnimation(){
  const data=await (await fetch("/api/animation")).json();
  const svg=$("#animsvg");
  drawGrid(svg, data, {paths:data.paths, animate:true});
  const paths=[...svg.querySelectorAll(".anim-path")];
  const lens=paths.map(p=>p.getTotalLength());
  paths.forEach((p,i)=>{p.style.strokeDasharray=lens[i]; p.style.strokeDashoffset=lens[i];});
  let t0=null; const DRAW=3200, HOLD=1100, CYCLE=DRAW+HOLD;
  function frame(t){
    if(!t0)t0=t; const e=(t-t0)%CYCLE, prog=Math.min(1,e/DRAW);
    paths.forEach((p,i)=>p.style.strokeDashoffset=lens[i]*(1-prog));
    requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

// ---------- misc ----------
function msg(sel,cls,t){const e=$(sel); e.className="msg "+(cls||""); e.textContent=t||"";}
async function loadState(){
  STATE=Object.assign(STATE, await (await fetch("/api/state")).json());
  STATE.user=STATE.user_instances||[];
  const b=$("#tokenBadge");
  b.className="badge "+(STATE.has_token?"on":"off");
  b.textContent=STATE.has_token?"QPU token connected":"No token · QA cached only";
  renderLists();
}
function init(){
  buildSizeSel(); buildPalette(); renderEditor();
  $("#clearBtn").onclick=()=>{ED.endpoints=[]; renderEditor();};
  $("#saveBtn").onclick=saveInstance;
  $("#encSel").onchange=()=>{applyDefaults(); updateSolveState();};
  $("#filterChk").onchange=updateSolveState;
  ["runsInp","saReads","saSweeps","qaReads","csInp"].forEach(id=>
    $("#"+id).oninput=updateSolveState);
  document.querySelectorAll("#solverSeg button").forEach(b=>b.onclick=()=>{
    document.querySelectorAll("#solverSeg button").forEach(x=>x.classList.remove("active"));
    b.classList.add("active"); SOLVER=b.dataset.solver; updateSolveState();});
  $("#solveBtn").onclick=solve;
  loadState().then(()=>{applyDefaults(); if(STATE.examples[0])selectInstance(STATE.examples[0]);});
  startAnimation();
}
init();
