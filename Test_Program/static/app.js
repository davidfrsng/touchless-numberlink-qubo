"use strict";
const U = 10, SVGNS = "http://www.w3.org/2000/svg";
const PALETTE = ["#F54242","#4287F5","#42F54E","#F5A742","#C342F5",
                 "#42F5E0","#F542A1","#9BF542","#4248F5","#F5E142"];
const $ = s => document.querySelector(s);
let STATE = {has_token:false, examples:[], user:[], defaults:{}, cache:{}};
let SELECTED = null, SOLVER = "sa";
let ED = {w:4, h:4, nc:3, color:0, endpoints:[]};

function el(tag, attrs){const e=document.createElementNS(SVGNS,tag);
  for(const k in attrs) e.setAttribute(k, attrs[k]); return e;}

// ============ background knowledge (left TOC) ============
const KNOWLEDGE = [
  ["The Flow Free puzzle",
   `On a grid, every color has two <b>endpoints</b>. The goal is to draw a path
    between each pair so that paths never cross and <b>every cell is filled</b>.
    It is a connectivity-constrained tiling problem — NP-hard in general.`],
  ["QUBO formulation",
   `Solvers here work on a <b>QUBO</b> (Quadratic Unconstrained Binary
    Optimization): binary variables whose quadratic energy is minimal exactly at a
    valid solution. Two encodings exist. <b>cell</b>: one variable per (cell,color);
    its degree constraint is cubic and needs extra <b>Rosenberg auxiliary</b>
    variables. <b>edge</b>: variables on grid edges; the degree constraint is
    natively quadratic, so it needs no auxiliaries — fewer variables and shorter
    chains.`],
  ["Preprocessing",
   `Three classical filters shrink the problem before the QUBO is built:
    endpoint-color, Manhattan-distance and degree-consistency. They remove
    impossible (cell,color) pairs — the single biggest lever for making instances
    solvable on the QPU. They are <b>sound</b> (they never remove a real solution),
    but the problem stays <b>NP-hard</b>: filtering only prunes the search space,
    it does not change the complexity class.`],
  ["Simulated Annealing (SA)",
   `A classical heuristic: start hot (random), cool down, accepting worse moves
    less and less often. Runs on the CPU, no embedding needed. It is the strong
    baseline the quantum annealer is measured against.`],
  ["Quantum Annealing & embedding",
   `A D-Wave QPU finds low-energy states physically. But its qubits are only
    sparsely connected, so each logical variable must be represented by a
    <b>chain</b> of physical qubits (<b>minor-embedding</b>). The
    <b>maximum chain length</b> is the key bottleneck: long chains break and
    distort the problem — this, not the qubit count, is the wall.`],
  ["Cycle handling (CEGAR)",
   `Coverage + degree alone allow disconnected loops of one color. CEGAR
    (counterexample-guided refinement) detects such cycles after sampling, adds a
    "no-good" penalty for each, and re-samples — until the solution is cycle-free.`],
  ["Evaluation metrics",
   `<b>Success rate</b> (+ Wilson CI), <b>p_gs</b> (ground-state hit rate, run- and
    read-level), <b>TTS₉₉</b> (time to reach a solution with 99% confidence),
    <b>ARPD</b> (average relative % deviation from the optimum, over the runs), the
    energy gap, and chain-break fraction. Energies are only comparable at identical
    penalties; ARPD/gap normalize that away.`],
];
function buildTOC(){
  const t=$("#toc"); t.innerHTML="";
  KNOWLEDGE.forEach(([title,body],i)=>{
    const d=document.createElement("details"); if(i===0) d.open=true;
    d.innerHTML=`<summary>${title}</summary><div class="body">${body}</div>`;
    t.appendChild(d);
  });
}

// ---------- grid drawing ----------
function drawGrid(svg, inst, opts={}){
  const w=inst.width, h=inst.height;
  svg.setAttribute("viewBox", `0 0 ${w*U} ${h*U}`);
  svg.innerHTML="";
  for(let y=0;y<h;y++)for(let x=0;x<w;x++)
    svg.appendChild(el("rect",{x:x*U+.4,y:y*U+.4,width:U-.8,height:U-.8,
      rx:1.4,fill:"#0c0e15",stroke:"#222838","stroke-width":.3}));
  if(opts.paths){
    for(const p of opts.paths){
      for(const c of p.cells)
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
  // Raw-cell rendering: tint every colored cell. The connecting lines come
  // either from the actually ACTIVE edges (opts.edges, edge encoding) or, as a
  // fallback, between all adjacent same-color cells (cell encoding). Showing
  // only the active edges reveals the true structure: two same-color cells that
  // are NOT joined by an active edge stay visually disconnected, so a relaxed
  // (invalid) edge solution is honestly shown as broken instead of a full path.
  if(opts.cells){
    const sol={};
    for(const c of opts.cells) if(c.color>=0) sol[c.x+","+c.y]=c.color;
    for(const c of opts.cells){
      if(c.color<0) continue;
      svg.appendChild(el("rect",{x:c.x*U+.4,y:c.y*U+.4,width:U-.8,height:U-.8,
        rx:1.4,fill:inst.colors[c.color],opacity:.18}));
    }
    const line=(x1,y1,x2,y2,col)=>svg.appendChild(el("line",{
      x1:x1*U+U/2,y1:y1*U+U/2,x2:x2*U+U/2,y2:y2*U+U/2,
      stroke:col,"stroke-width":U*0.46,"stroke-linecap":"round"}));
    if(opts.edges){
      // edge encoding: draw ONLY the active edge variables
      for(const e of opts.edges) line(e.x1,e.y1,e.x2,e.y2,inst.colors[e.color]);
    } else {
      // cell encoding: connect all adjacent same-color cells
      for(const c of opts.cells){
        if(c.color<0) continue;
        for(const [dx,dy] of [[1,0],[0,1]])
          if(sol[(c.x+dx)+","+(c.y+dy)]===c.color)
            line(c.x,c.y,c.x+dx,c.y+dy,inst.colors[c.color]);
      }
    }
  }
  for(const e of inst.endpoints)
    svg.appendChild(el("circle",{cx:e.x*U+U/2,cy:e.y*U+U/2,r:U*0.33,
      fill:inst.colors[e.color],stroke:"#0c0e15","stroke-width":.6}));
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

// ---------- editor (size + color count first, then palette) ----------
function fillSel(sel, lo, hi, val){
  sel.innerHTML="";
  for(let n=lo;n<=hi;n++) sel.add(new Option(n, n));
  sel.value=val;
}
function maxColors(){ return Math.min(PALETTE.length, Math.floor(ED.w*ED.h/2)); }
function buildEditorControls(){
  fillSel($("#wSel"),3,12,ED.w); fillSel($("#hSel"),3,12,ED.h);
  fillSel($("#ncSel"),2,maxColors(),Math.min(ED.nc,maxColors()));
  $("#wSel").onchange=$("#hSel").onchange=()=>{
    ED.w=+$("#wSel").value; ED.h=+$("#hSel").value; ED.endpoints=[];
    fillSel($("#ncSel"),2,maxColors(),Math.min(ED.nc,maxColors()));
    ED.nc=+$("#ncSel").value; if(ED.color>=ED.nc)ED.color=0;
    buildPalette(); renderEditor();
  };
  $("#ncSel").onchange=()=>{ED.nc=+$("#ncSel").value;
    if(ED.color>=ED.nc)ED.color=0;
    ED.endpoints=ED.endpoints.filter(e=>e.color<ED.nc);
    buildPalette(); renderEditor();};
}
function buildPalette(){
  const p=$("#palette"); p.innerHTML="";
  for(let i=0;i<ED.nc;i++){
    const d=document.createElement("div");
    d.className="swatch"+(i===ED.color?" sel":""); d.style.background=PALETTE[i];
    d.onclick=()=>{ED.color=i; buildPalette();};
    p.appendChild(d);
  }
}
function renderEditor(){
  const inst={width:ED.w,height:ED.h,num_colors:ED.nc,colors:PALETTE,
    endpoints:ED.endpoints};
  const svg=drawGrid($("#editorsvg"), inst);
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
    body:JSON.stringify({width:ED.w,height:ED.h,colors:PALETTE.slice(0,ED.nc),
      endpoints:ED.endpoints})});
  const j=await r.json();
  if(!j.ok){msg("#editorMsg","bad",j.error||"Could not save."); return;}
  msg("#editorMsg","ok","Saved – valid Flow-Free puzzle ✔");
  await loadState();
  switchInstTab("pick");
  selectInstance(STATE.user.find(u=>u.path===j.path)||j);
}

// ---------- instance lists ----------
function instCard(inst){
  const d=document.createElement("div");
  d.className="inst"+(SELECTED&&SELECTED.path===inst.path?" sel":"");
  const emb=inst.qa_embeddable?"":' · <span style="color:var(--warn)">SA/SAT</span>';
  d.innerHTML=`<span>${inst.name}</span><span class="tag">${inst.num_colors} colors${emb}</span>`;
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
  $("#selName").textContent=inst.name+" · "+inst.width+"×"+inst.height;
  // Some instances prefer a specific encoding (e.g. the cycle demo needs cell,
  // because edge degenerates on loose instances and its lowest-energy sample
  // can violate the degree constraint).
  if(inst.default_encoding){ $("#encSel").value=inst.default_encoding; applyDefaults(); }
  drawGrid($("#selsvg"), inst);
  $("#verdict").textContent=""; $("#metrics").innerHTML="";
  $("#resultsvg").innerHTML="";
  updateSolveState();
}
function switchInstTab(tab){
  document.querySelectorAll("#instSeg button").forEach(b=>
    b.classList.toggle("active", b.dataset.tab===tab));
  $("#pickPanel").classList.toggle("hidden", tab!=="pick");
  $("#createPanel").classList.toggle("hidden", tab!=="create");
}

// ---------- settings ----------
function applyDefaults(){
  const d=STATE.defaults[$("#encSel").value]||{};
  $("#runsInp").value=d.num_runs; $("#saReads").value=d.sa_reads;
  $("#saSweeps").value=d.sa_sweeps; $("#qaReads").value=d.qa_reads;
  $("#annealInp").value=d.anneal_us; $("#csInp").value=d.cs;
  $("#aInp").value=d.A; $("#bInp").value=d.B; $("#mInp").value=d.M;
  $("#filterChk").checked=true;
}
function settingsDefault(){
  const d=STATE.defaults[$("#encSel").value]||{};
  return $("#filterChk").checked && +$("#runsInp").value===d.num_runs
    && +$("#saReads").value===d.sa_reads && +$("#saSweeps").value===d.sa_sweeps
    && +$("#qaReads").value===d.qa_reads && +$("#annealInp").value===d.anneal_us
    && +$("#csInp").value===d.cs
    && +$("#aInp").value===d.A && +$("#bInp").value===d.B && +$("#mInp").value===d.M;
}
function qaAllowed(){
  if(!SELECTED) return false;
  if(STATE.has_token) return true;
  const key=SELECTED.id+"|"+$("#encSel").value;
  return SELECTED.kind==="example" && STATE.cache[key] && settingsDefault();
}
function updateSolveState(){
  $("#saOnly").classList.toggle("hidden", SOLVER!=="sa");
  $("#qaOnly").classList.toggle("hidden", SOLVER!=="qa");
  $("#satOnly").classList.toggle("hidden", SOLVER!=="sat");
  $("#penaltyGrp").classList.toggle("hidden", SOLVER==="sat"); // SA+QA share A/B/M+CEGAR
  $("#runsWrap").classList.toggle("hidden", SOLVER==="sat");   // SAT: no runs
  $("#encWrap").classList.toggle("hidden", SOLVER==="sat");    // SAT: no encoding
  let ok=!!SELECTED, note="";
  if(SOLVER==="qa"){
    if(!STATE.has_token && !(SELECTED&&SELECTED.qa_embeddable)){ok=false;
      note="QA can only embed grids up to ~7×7 on the QPU.";}
    else if(!qaAllowed()){ok=false;
      note=STATE.has_token?"":"Live QA needs a D-Wave token (connect it top-right). "+
        "Without one, QA runs only on the example instances at default settings.";}
    else if(!STATE.has_token) note="Showing a cached QA result (no token).";
  }
  $("#solveBtn").disabled=!ok;
  // Cycle detection only applies to SA/QA (SAT always returns an exact,
  // cycle-free solution), so the checkbox is hidden for SAT.
  const cw=$("#cycleWrap");
  if(cw) cw.classList.toggle("hidden", SOLVER==="sat");
  const sw=$("#seedWrap");
  if(sw) sw.classList.toggle("hidden", SOLVER==="sat");  // SAT is deterministic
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
    filter:$("#filterChk").checked,
    cycles:$("#cycleChk").checked ? "penalty" : "none"});
  if(!settingsDefault()){
    p.set("num_runs",$("#runsInp").value);
    p.set("sa_reads",$("#saReads").value); p.set("sa_sweeps",$("#saSweeps").value);
    p.set("qa_reads",$("#qaReads").value); p.set("anneal_us",$("#annealInp").value);
    p.set("cs",$("#csInp").value);
    p.set("A",$("#aInp").value); p.set("B",$("#bInp").value); p.set("M",$("#mInp").value);
  }
  // Seed is independent of the default-settings gate: empty = random
  // (non-deterministic), a value = reproducible runs.
  const seedv=$("#seedInp").value.trim();
  if(seedv!=="") p.set("seed",seedv);
  setSolving(true);
  step("run",'<div class="spin"></div>',"Starting…","");
  $("#steps").scrollIntoView({behavior:"smooth", block:"nearest"});
  ES=new EventSource("/api/solve_stream?"+p.toString());
  ES.onmessage=e=>handle(JSON.parse(e.data));
  ES.onerror=()=>{if(ES) ES.close(); setSolving(false);};
}
function setSolving(on){
  const b=$("#solveBtn");
  b.classList.toggle("loading", on);
  if(on){ b.disabled=true;
    b.innerHTML='<div class="spin"></div> Solving…'; }
  else{ b.textContent="Solve"; updateSolveState(); }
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
        `${e.variables} variables · ${e.quadratic} couplings · ${e.aux} aux · `+
        `${e.density}% dense`); break;
    case "reference":
      step(e.found?"ok":"bad", e.found?"◎":"!",
        e.found?"Ground-state reference (SAT)":"No reference",
        e.found?`theoretical min energy E=${e.theoretical_min_energy} · ${e.note}`:e.note);
      break;
    case "embedding_search":
      RUNSTEP=step("run",'<div class="spin"></div>',"Searching QPU embedding…",""); break;
    case "embedding":
      if(RUNSTEP){RUNSTEP.className="step ok";
        RUNSTEP.querySelector(".ic").textContent="◉";
        RUNSTEP.querySelector("b").textContent="Embedded on QPU";
        RUNSTEP.querySelector(".meta")?.remove();
        RUNSTEP.querySelector(".t").insertAdjacentHTML("beforeend",
          `<div class="meta">${e.physical_qubits} qubits · max chain `+
          `${e.max_chain_length} · mean ${e.mean_chain_length}</div>`);}
      RUNSTEP=null; break;
    case "run":
      RUNAGG.n=e.index; if(e.valid)RUNAGG.valid++;
      RUNAGG.best=Math.min(RUNAGG.best, e.energy);
      if(!RUNSTEP) RUNSTEP=step("run",'<div class="spin"></div>',"Sampling…","");
      RUNSTEP.querySelector("b").textContent=`Sampling (${e.index}/${e.total})`;
      let m=RUNSTEP.querySelector(".meta")||(()=>{const d=document.createElement("div");
        d.className="meta"; RUNSTEP.querySelector(".t").appendChild(d); return d;})();
      m.textContent=`valid ${RUNAGG.valid}/${e.index} · best E=${RUNAGG.best}`+
        (e.cegar_iter?` · CEGAR ${e.cegar_iter}`:"")+
        (e.qpu_seconds?` · ${e.qpu_seconds}s QPU`:"");
      break;
    case "verify":
      if(RUNSTEP){RUNSTEP.className="step ok";
        RUNSTEP.querySelector(".ic").textContent="✓"; RUNSTEP=null;}
      step("ok","✔","Verified against the rules",
        `${e.valid_runs}/${e.total_runs} runs valid · ${e.note}`); break;
    case "qpu_budget":
      step("ok","⏱","QPU time",
        `${e.total_qpu_seconds}s total · ${e.mean_qpu_seconds}s mean / run`); break;
    case "cached_note":
      step("ok","💾","Cached QA result","no token – replayed from a stored run"); break;
    case "error":
      if(ES)ES.close(); setSolving(false);
      if(RUNSTEP){RUNSTEP.className="step bad";RUNSTEP.querySelector(".ic").textContent="!";}
      step("bad","✕","Stopped", e.reason); break;
    case "solved":
      if(ES)ES.close(); setSolving(false);
      step("ok","✓","Done","full pipeline complete");
      renderResult(e); break;
  }
}
function renderResult(e){
  const m=e.metrics||{};
  const solved = e.solved!==undefined ? e.solved : m.valid;
  $("#verdict").className="verdict "+(solved?"ok":"bad");
  $("#verdict").textContent=solved?"Solved ✔":"Not solved";
  if(e.solution&&e.solution.length)
    drawGrid($("#resultsvg"), SELECTED, {cells:e.solution, edges:e.edges});

  if(e.solver==="sat"){
    renderGroups([["SAT result",[
      ["Solver","SAT (Glucose3 + CEGAR)"],
      ["Valid", m.valid?"yes":"no"],
      ["Wall time", fmt(m.wall_seconds,"s")]]]]);
    return;
  }
  const ci=m.success_rate_ci95?` [${(m.success_rate_ci95[0]*100).toFixed(0)}–${(m.success_rate_ci95[1]*100).toFixed(0)}%]`:"";
  const groups=[
    ["Result",[
      ["Success rate",(m.success_rate*100).toFixed(0)+"%"+ci+`  (${m.valid_runs}/${m.total_runs})`],
      ["p_gs (run-level)", m.p_gs_run_level],
      ["p_gs (read-level)", m.p_gs_read_level],
      ["TTS₉₉ (wall)", fmt(m.tts_99_wall_seconds,"s")],
      ["TTS₉₉ (QPU)", fmt(m.tts_99_qpu_seconds,"s")],
      ["Mean CEGAR iter", m.mean_cegar_iterations]]],
    ["Energy",[
      ["Best energy", m.best_energy],
      ["Mean energy", m.mean_energy],
      ["Median energy", m.median_energy],
      ["Std energy", m.std_energy],
      ["Theoretical min", m.theoretical_min_energy],
      ["Energy gap", m.energy_gap_to_min],
      ["Approx. ratio", m.approximation_ratio_best],
      ["ARPD", fmt(m.arpd_percent,"%")]]],
    ["Violations (mean / run)",[
      ["Total", m.mean_violations],
      ["Coverage", m.violations_by_category?.coverage],
      ["Endpoint", m.violations_by_category?.endpoint],
      ["Degree", m.violations_by_category?.degree],
      ["Cycle", m.violations_by_category?.cycle]]],
    ["QUBO",[
      ["Variables", m.qubo_variables],
      ["Quadratic terms", m.qubo_quadratic],
      ["Aux (Rosenberg)", m.qubo_aux],
      ["Density", fmt(m.qubo_density_percent,"%")]]],
  ];
  if(e.solver==="qa"){
    groups.push(["Embedding",[
      ["Physical qubits", m.physical_qubits],
      ["Max chain length", m.max_chain_length],
      ["Mean chain length", m.mean_chain_length],
      ["Chain-break", fmt(m.mean_chain_break_percent,"%")],
      ["Embedding search", fmt(m.embedding_search_seconds,"s")]]]);
    groups.push(["Timing (QPU)",[
      ["Total QPU", fmt(m.total_qpu_seconds,"s")],
      ["Mean QPU / run", fmt(m.mean_qpu_seconds,"s")],
      ["Mean wall / run", fmt(m.mean_wall_seconds,"s")]]]);
  }else{
    groups.push(["Timing",[["Mean wall / run", fmt(m.mean_wall_seconds,"s")]]]);
  }
  renderGroups(groups);
}
function fmt(v,unit){
  if(v===undefined||v===null) return null;
  if(typeof v==="number" && !Number.isInteger(v))
    v = Math.abs(v)>=100 ? +v.toFixed(1) : +v.toFixed(3);
  return v+(unit?" "+unit:"");
}
function renderGroups(groups){
  const wrap=$("#metrics"); wrap.innerHTML="";
  for(const [title,rows] of groups){
    const r=rows.filter(([,v])=>v!==undefined&&v!==null);
    if(!r.length) continue;
    const g=document.createElement("div"); g.className="mgroup";
    g.innerHTML=`<div class="mh">${title}</div><table>`+
      r.map(([k,v])=>`<tr><td>${k}</td><td>${v}</td></tr>`).join("")+`</table>`;
    wrap.appendChild(g);
  }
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

// ---------- token ----------
async function connectToken(){
  const tok=$("#tokenInput").value.trim();
  if(!tok){msg("#tokenMsg","bad","Paste a token first."); return;}
  msg("#tokenMsg","","Connecting…");
  try{
    const r=await fetch("/api/set_token",{method:"POST",
      headers:{"Content-Type":"application/json"},body:JSON.stringify({token:tok})});
    const j=await r.json();
    if(j.ok){msg("#tokenMsg","ok","Connected ✔"); $("#tokenInput").value="";
      await loadState(); updateSolveState();
      setTimeout(()=>$("#tokenEntry").classList.add("hidden"), 900);}
    else msg("#tokenMsg","bad", j.error||"Token rejected.");
  }catch(err){msg("#tokenMsg","bad","Connection failed.");}
}

// ---------- misc ----------
function msg(sel,cls,t){const e=$(sel); if(!e)return; e.className="msg "+(cls||""); e.textContent=t||"";}
async function loadState(){
  STATE=Object.assign(STATE, await (await fetch("/api/state")).json());
  STATE.user=STATE.user_instances||[];
  const b=$("#tokenBadge");
  b.className="badge "+(STATE.has_token?"on":"off");
  b.textContent=STATE.has_token?"QPU token connected · click to change":"No token · click to add";
  // entry stays collapsed by default; the badge toggles it (also when connected)
  $("#tokenEntry").classList.add("hidden");
  renderLists();
}
function init(){
  buildTOC();
  const yr=$("#year"); if(yr) yr.textContent=new Date().getFullYear();
  buildEditorControls(); buildPalette(); renderEditor();
  $("#clearBtn").onclick=()=>{ED.endpoints=[]; renderEditor();};
  $("#saveBtn").onclick=saveInstance;
  $("#encSel").onchange=()=>{applyDefaults(); updateSolveState();};
  $("#filterChk").onchange=updateSolveState;
  ["runsInp","saReads","saSweeps","qaReads","annealInp","csInp",
   "aInp","bInp","mInp"].forEach(id=>$("#"+id).oninput=updateSolveState);
  document.querySelectorAll("#instSeg button").forEach(b=>
    b.onclick=()=>switchInstTab(b.dataset.tab));
  document.querySelectorAll("#solverSeg button").forEach(b=>b.onclick=()=>{
    document.querySelectorAll("#solverSeg button").forEach(x=>x.classList.remove("active"));
    b.classList.add("active"); SOLVER=b.dataset.solver; updateSolveState();});
  $("#solveBtn").onclick=solve;
  $("#tokenBtn").onclick=connectToken;
  $("#tokenBadge").onclick=()=>$("#tokenEntry").classList.toggle("hidden");
  $("#tokenInput").addEventListener("keydown",e=>{if(e.key==="Enter")connectToken();});
  loadState().then(()=>{applyDefaults(); if(STATE.examples[0])selectInstance(STATE.examples[0]);});
  startAnimation();
}
init();
