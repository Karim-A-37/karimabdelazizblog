(function(){
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
const qs=new URLSearchParams(location.search);
if(qs.get('t')){sessionStorage.setItem('tok',qs.get('t'));history.replaceState(null,'','/');}
const TOK=sessionStorage.getItem('tok')||'';
const esc=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,body){
  const o={headers:{'X-Token':TOK}};
  if(body!==undefined){o.method='POST';o.headers['Content-Type']='application/json';o.body=JSON.stringify(body);}
  const r=await fetch('/api/'+path,o);const j=await r.json();
  if(!r.ok)throw new Error(j.error||r.statusText);return j;
}
function toast(m,err){const t=document.createElement('div');t.className='toast'+(err?' err':'');t.textContent=m;$('#toasts').appendChild(t);setTimeout(()=>t.remove(),4500);}
function confirmBox(msg){return new Promise(res=>{const m=$('#modal');$('#modalCard').innerHTML=`<p style="margin-top:0">${esc(msg)}</p><div class="row"><span class="sp"></span><button class="ghost" id="cn">Cancel</button><button class="btn" id="cy">Confirm</button></div>`;m.classList.remove('hidden');$('#cn').onclick=()=>{m.classList.add('hidden');res(false)};$('#cy').onclick=()=>{m.classList.add('hidden');res(true)};});}
setInterval(()=>api('heartbeat').catch(()=>{}),4000);api('heartbeat').catch(()=>{});
const th=localStorage.getItem('theme')||'dark';document.documentElement.dataset.theme=th;
$('#themeBtn').onclick=()=>{const n=document.documentElement.dataset.theme==='dark'?'light':'dark';document.documentElement.dataset.theme=n;localStorage.setItem('theme',n);};

const IC={ov:'<path d="M3 12l9-8 9 8v8a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/>',pub:'<path d="M22 2L11 13M22 2l-7 20-4-9-9-4z"/>',lib:'<path d="M4 4h6v16H4zM14 4h6v16h-6z"/>',dep:'<path d="M12 3v12m0 0l-4-4m4 4l4-4M4 21h16"/>',hl:'<path d="M3 12h4l3-8 4 16 3-8h4"/>',st:'<path d="M14 7l3-3 3 3-3 3zM4 20l9-9 3 3-9 9H4z"/>',set:'<circle cx="12" cy="12" r="3"/><path d="M12 2v3M12 19v3M2 12h3M19 12h3M5 5l2 2M17 17l2 2M5 19l2-2M17 7l2-2"/>'};
const PAGES=[['overview','Overview','ov'],['publish','Publish','pub'],['library','Library','lib'],['deploy','Deploy & Sync','dep'],['health','Site Health','hl'],['studio','Studio','st'],['settings','Settings','set']];
$('#nav').innerHTML=PAGES.map(p=>`<button data-p="${p[0]}"><svg viewBox="0 0 24 24">${IC[p[2]]}</svg>${p[1]}</button>`).join('');
let cur='',timers=[];
function go(p){timers.forEach(clearInterval);timers=[];cur=p;$$('#nav button').forEach(b=>b.classList.toggle('on',b.dataset.p===p));$('#pageTitle').textContent=PAGES.find(x=>x[0]===p)[1];$('#view').innerHTML='<div class="grid g4"><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div><div class="skeleton"></div></div>';R[p]().catch(e=>{$('#view').innerHTML=`<div class="card">Error: ${esc(e.message)}</div>`});}
$$('#nav button').forEach(b=>b.onclick=()=>go(b.dataset.p));

async function refreshStatus(){try{const s=await api('live');const ci=s.ci&&s.ci[0];
 $('#status').innerHTML=`<span><i class="${s.code===200?'ok':'bad'}"></i>site ${s.code||'down'} · ${s.ms}ms</span><span><i class="${s.watcher?'ok':'warn'}"></i>watcher ${s.watcher?'on':'off'}</span><span><i class="${!ci?'warn':ci.conclusion==='success'?'ok':ci.status!=='completed'?'warn':'bad'}"></i>CI ${ci?(ci.conclusion||ci.status):'?'}</span>${s.lock?'<span><i class="warn"></i>deploying</span>':''}`;return s;}catch(e){}}
refreshStatus();setInterval(refreshStatus,20000);

function jobPanel(id,onDone){
  const box=document.createElement('div');box.innerHTML='<div class="steps"></div><div class="log"></div>';
  let stop=false;
  const tick=async()=>{if(stop)return;const j=await api('jobs/'+id);
   $('.steps',box).innerHTML=j.steps.map(s=>`<div class="step"><span class="dot ${s.status}"></span>${esc(s.label)}</div>`).join('');
   const lg=$('.log',box);lg.innerHTML=j.log.map(l=>`<div class="${/ERROR|\[!!\]|fatal/i.test(l)?'e':/WARN/.test(l)?'w':l.startsWith('==')?'s':''}">${esc(l)}</div>`).join('');lg.scrollTop=lg.scrollHeight;
   if(j.status==='running')setTimeout(tick,600);else{stop=true;onDone&&onDone(j);}};
  tick();return box;
}
async function runJob(path,body,mount,after){const r=await api(path,body);mount.innerHTML='';mount.appendChild(jobPanel(r.job,j=>{toast(j.status==='ok'?'Done':'Failed',j.status!=='ok');refreshStatus();after&&after(j)}));}
const open=(what,arg)=>api('open',{what,arg}).catch(e=>toast(e.message,1));

function md(src){
  let h=esc(src).replace(/\r/g,'');const blocks=[];
  h=h.replace(/```(\w*)\n([\s\S]*?)```/g,(m,l,c)=>{blocks.push(`<pre>${c}</pre>`);return `\u0000${blocks.length-1}\u0000`});
  h=h.replace(/^&gt; \[!(\w+)\][+-]?\s*(.*)$/gm,'<div class="co"><b>$1 $2</b></div>');
  h=h.replace(/!\[\[([^\]|]+)[^\]]*\]\]/g,'<span class="chip">🖼 $1</span>').replace(/\[\[([^\]|#]+)[^\]]*\]\]/g,'<span class="chip">↗ $1</span>');
  h=h.replace(/==([^=\n]+)==/g,'<mark>$1</mark>').replace(/\*\*([^*\n]+)\*\*/g,'<b>$1</b>').replace(/\*([^*\n]+)\*/g,'<i>$1</i>').replace(/`([^`\n]+)`/g,'<code>$1</code>');
  h=h.replace(/^### (.*)$/gm,'<h3>$1</h3>').replace(/^## (.*)$/gm,'<h2>$1</h2>').replace(/^# (.*)$/gm,'<h1>$1</h1>');
  h=h.replace(/^&gt; (.*)$/gm,'<blockquote>$1</blockquote>').replace(/^- \[( |x)\] (.*)$/gm,(m,x,t)=>`<div>${x==='x'?'☑':'☐'} ${t}</div>`).replace(/^[-*] (.*)$/gm,'<div>• $1</div>');
  h=h.replace(/((?:^\|.*\|\s*\n?)+)/gm,t=>{const rows=t.trim().split('\n').filter(r=>!/^\|[\s:|-]+\|$/.test(r.trim()));return '<table>'+rows.map((r,i)=>'<tr>'+r.split('|').slice(1,-1).map(c=>i?`<td>${c}</td>`:`<th>${c}</th>`).join('')+'</tr>').join('')+'</table>'});
  h=h.split(/\n{2,}/).map(p=>/^\s*<(h\d|pre|div|table|blockquote)/.test(p)?p:`<p>${p.replace(/\n/g,'<br>')}</p>`).join('');
  return h.replace(/\u0000(\d+)\u0000/g,(m,i)=>blocks[i]);
}

function readFileB64(file){
  return new Promise((res,rej)=>{const fr=new FileReader();fr.onload=()=>{const s=String(fr.result||'');res(s.slice(s.indexOf(',')+1));};fr.onerror=rej;fr.readAsDataURL(file);});
}

const R={};
R.overview=async()=>{
 const o=await api('overview');
 const today=new Date();const cells=[];for(let i=181;i>=0;i--){const d=new Date(today-i*864e5).toISOString().slice(0,10);const n=o.heat[d]||0;cells.push(`<span class="${n>=4?'l3':n>=2?'l2':n?'l1':''}" title="${d}: ${n}"></span>`)}
 const st=[['notes','Notes'],['projects','Projects'],['words','Words'],['minutes','Reading min'],['series','Series'],['tags','Tags'],['images','Images'],['unpublished','Unpublished notes']];
 $('#view').innerHTML=`<div class="grid g4">${st.map(x=>`<div class="card stat"><b>${o[x[0]].toLocaleString()}</b><span>${x[1]}</span></div>`).join('')}</div>
 <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Quick actions</h3><div class="row"><button class="btn" id="qa1">Deploy now</button><button class="ghost" id="qa2">Sync + verify</button><button class="ghost" id="qa3">Open blog</button><button class="ghost" id="qa4">Open Obsidian</button><button class="ghost" id="qa5">Repo folder</button></div><div id="qaOut" style="margin-top:12px"></div></div>
 <div class="card"><h3>Live site &amp; CI</h3><div id="liveBox" class="muted mono">Checking live site &amp; CI...</div></div></div>
 <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Activity · 26 weeks</h3><div class="heat">${cells.join('')}</div></div>
 <div class="card"><h3>Recent commits</h3>${o.commits.slice(0,8).map(c=>`<div class="row" style="margin-bottom:5px"><span class="chip">${c.hash}</span><span class="sp">${esc(c.msg)}</span><span class="muted mono" style="font-size:11px">${new Date(c.ts*1000).toLocaleDateString()}</span></div>`).join('')}</div></div>`;
 $('#qa1').onclick=()=>runJob('deploy',{},$('#qaOut'));$('#qa2').onclick=()=>runJob('sync',{},$('#qaOut'));
 $('#qa3').onclick=()=>open('url','https://karimabdelazizblog.tech');$('#qa4').onclick=()=>open('vault');$('#qa5').onclick=()=>open('repo');
 api('live').then(s=>{const box=$('#liveBox');if(!box)return;box.className='';box.innerHTML=`<div class="mono">HTTP ${s.code||'down'} · ${s.ms} ms</div><div style="margin-top:10px">${(s.ci||[]).map(c=>`<div class="row" style="margin-bottom:4px"><span class="dot ${c.conclusion==='success'?'ok':c.status!=='completed'?'running':'error'}"></span><span class="sp">${esc(c.title)}</span><a class="muted" href="#" data-u="${c.url}">${c.conclusion||c.status}</a></div>`).join('')||'<span class="muted">CI info unavailable offline</span>'}</div>`;$$('[data-u]',box).forEach(a=>a.onclick=e=>{e.preventDefault();open('url',a.dataset.u)});}).catch(()=>{});
};

R.publish=async()=>{
 let [cands,tagsF]=await Promise.all([api('candidates'),api('folders?section=posts')]);
 let sel=null,note=null,folders=tagsF.folders,tags=[];
 $('#view').innerHTML=`<div class="pub">
  <div class="card">
    <div class="dropzone" id="dropzone"><b>+ Upload .md / images</b><span>Drop files here or click to browse</span><input type="file" id="upFile" multiple accept=".md,.png,.jpg,.jpeg,.gif,.webp,.svg" class="hidden"></div>
    <input id="q" placeholder="Search Obsidian notes...">
    <div class="scroll" id="list" style="margin-top:8px"></div>
  </div>
  <div class="card"><div class="scroll md" id="prev"><p class="muted">Select an Obsidian note on the left or drop a .md file to preview and publish directly to your blog.</p></div></div>
  <div class="card"><div class="scroll" id="form"><p class="muted">Publish settings &amp; pre-flight checks appear here.</p></div></div>
 </div>`;

 const dz=$('#dropzone'), upIn=$('#upFile');
 dz.onclick=()=>upIn.click();
 dz.ondragover=e=>{e.preventDefault();dz.classList.add('over')};
 dz.ondragleave=()=>dz.classList.remove('over');
 const handleFiles=async fileList=>{
  const arr=[...fileList];if(!arr.length)return;
  try{
    const payload=[];
    for(const f of arr){payload.push({name:f.name,b64:await readFileB64(f)});}
    const r=await api('upload',{files:payload});
    toast('Uploaded '+r.uploaded.length+' file(s)');
    cands=await api('candidates');draw();
    if(r.md&&r.md.length)pick(r.md[0]);
  }catch(e){toast(e.message,1);}
 };
 dz.ondrop=e=>{e.preventDefault();dz.classList.remove('over');handleFiles(e.dataTransfer.files);};
 upIn.onchange=()=>{handleFiles(upIn.files);upIn.value='';};

 const draw=()=>{const f=$('#q').value.toLowerCase();$('#list').innerHTML=cands.filter(c=>(c.title+c.path).toLowerCase().includes(f)).map(c=>`<div class="item ${sel===c.path?'on':''}" data-p="${esc(c.path)}">${esc(c.title)}<small>${esc(c.folder||'vault root')} · ${c.words}w · ${c.images} img</small></div>`).join('')||'<p class="muted">Nothing found.</p>';
  $$('.item').forEach(i=>i.onclick=()=>pick(i.dataset.p));};
 $('#q').oninput=draw;draw();

 async function pick(p){sel=p;draw();note=await api('note?path='+encodeURIComponent(p));$('#prev').innerHTML='<h2>'+esc(note.title)+'</h2>'+md(note.body);
  const fm=note.fm;tags=(Array.isArray(fm.tags)?fm.tags:[]).map(String);
  $('#form').innerHTML=`<label>Section</label><select id="f_sec"><option>posts</option><option>projects</option></select>
  <label>Series / folder</label><select id="f_fold"></select><input id="f_newfold" class="hidden" placeholder="New series name" style="margin-top:6px">
  <label>Subfolder (e.g. Day-7)</label><input id="f_sub"><label>Title</label><input id="f_title" value="${esc(note.title)}"><label>Slug</label><input id="f_slug">
  <label>Date</label><input id="f_date" type="date" value="${esc(String(fm.date||new Date().toISOString().slice(0,10)).slice(0,10))}">
  <label>Tags (comma separated)</label><input id="f_tags" value="${esc(tags.join(', '))}" list="tagdl"><datalist id="tagdl">${tagsF.tags.map(t=>`<option value="${esc(t)}">`).join('')}</datalist>
  <label>Description</label><textarea id="f_desc" rows="2">${esc(fm.description||'')}</textarea>
  <div class="row" style="margin-top:10px"><label style="margin:0"><input type="checkbox" id="f_toc" checked style="width:auto"> ToC</label><label style="margin:0"><input type="checkbox" id="f_move" style="width:auto"> Move</label><label style="margin:0"><input type="checkbox" id="f_ow" style="width:auto"> Overwrite</label></div>
  <div id="pf" style="margin:12px 0"></div><div class="row"><button class="ghost" id="b_dry">Dry run</button><button class="btn" id="b_post">Post it 🚀</button></div><div id="jobOut" style="margin-top:12px"></div>`;
  const slugify=s=>s.toLowerCase().replace(/[^a-z0-9]+/g,'-').replace(/^-|-$/g,'');
  $('#f_slug').value=slugify(note.title);$('#f_title').oninput=()=>{$('#f_slug').value=slugify($('#f_title').value)};
  const fillFolders=async()=>{const sec=$('#f_sec').value;folders=(await api('folders?section='+sec)).folders;$('#f_fold').innerHTML='<option value="">(none)</option>'+folders.map(f=>`<option>${esc(f.name)}</option>`).join('')+'<option value="__new">New series…</option>';};
  await fillFolders();$('#f_sec').onchange=()=>{fillFolders().then(chk)};
  $('#f_fold').onchange=()=>{const n=$('#f_fold').value==='__new';$('#f_newfold').classList.toggle('hidden',!n);const f=folders.find(x=>x.name===$('#f_fold').value);if(f){const nums=f.subs.map(s=>(s.match(/(\d+)$/)||[])[1]).filter(Boolean).map(Number);if(nums.length&&!$('#f_sub').value)$('#f_sub').value=(f.subs[0].replace(/\d+$/,''))+(Math.max(...nums)+1);}chk()};
  const body=()=>({path:sel,section:$('#f_sec').value,folder:$('#f_fold').value==='__new'?$('#f_newfold').value.trim():$('#f_fold').value,sub:$('#f_sub').value.trim(),title:$('#f_title').value.trim(),slug:$('#f_slug').value.trim(),date:$('#f_date').value,tags:$('#f_tags').value.split(',').map(s=>s.trim()).filter(Boolean),description:$('#f_desc').value.trim(),toc:$('#f_toc').checked,mode:$('#f_move').checked?'move':'copy',overwrite:$('#f_ow').checked});
  let t;const chk=()=>{clearTimeout(t);t=setTimeout(async()=>{try{const r=await api('preflight',body());$('#pf').innerHTML=r.checks.map(c=>`<div class="chk ${c.level}"><i>${c.ok?'✓':c.level==='warn'?'!':'✗'}</i><span>${esc(c.label)} <span class="muted">${esc(c.detail)}</span></span></div>`).join('')+`<div class="muted mono" style="margin-top:6px">→ ${esc(r.url)}</div>`;$('#b_post').disabled=!r.can_post;}catch(e){$('#pf').textContent=e.message}},220)};
  $$('#form input,#form select,#form textarea').forEach(el=>el.addEventListener('input',chk));chk();
  const go2=dry=>runJob('publish',{...body(),dry},$('#jobOut'),j=>{if(j.status==='ok'&&!dry&&j.result.live){$('#jobOut').insertAdjacentHTML('beforeend',`<div class="card" style="margin-top:10px">Published ✓ <button class="btn sm" id="ol">Open live post</button> <button class="ghost sm" id="oo">Open in Obsidian</button></div>`);$('#ol').onclick=()=>open('url',j.result.live);$('#oo').onclick=()=>open('obsidian',j.result.dest)}});
  $('#b_dry').onclick=()=>go2(true);$('#b_post').onclick=()=>go2(false);window._publish=()=>$('#b_post').click();}
};

R.library=async()=>{
 const notes=await api('library');let key='date',dir=-1,f='';
 $('#view').innerHTML=`<div class="row" style="margin-bottom:12px"><input id="lq" placeholder="Filter notes by title, tag, series..." style="max-width:340px"><span class="muted" id="lc"></span></div><div class="card"><div id="lt"></div></div>`;
 const openEdit=n=>{
  const m=$('#modal');
  $('#modalCard').innerHTML=`<h3 style="margin:0 0 10px;text-transform:uppercase;font-size:12px;color:var(--mut)">Edit frontmatter</h3>
   <label>Title</label><input id="em_t" value="${esc(n.title)}">
   <label>Date</label><input id="em_d" type="date" value="${esc(n.date)}">
   <label>Description</label><textarea id="em_desc" rows="2">${esc(n.description||'')}</textarea>
   <label>Tags (comma separated)</label><input id="em_tags" value="${esc(n.tags.join(', '))}">
   <label>Series (comma separated)</label><input id="em_ser" value="${esc(n.series.join(', '))}">
   <label>Weight</label><input id="em_w" type="number" value="${n.weight<999?n.weight:''}">
   <div class="row" style="margin-top:14px"><span class="sp"></span><button class="ghost" id="ec">Cancel</button><button class="btn" id="es">Save frontmatter</button></div>`;
  m.classList.remove('hidden');
  $('#ec').onclick=()=>m.classList.add('hidden');
  $('#es').onclick=async()=>{
    try{
      await api('library/edit',{path:n.path,title:$('#em_t').value,date:$('#em_d').value,description:$('#em_desc').value,tags:$('#em_tags').value.split(',').map(s=>s.trim()).filter(Boolean),series:$('#em_ser').value.split(',').map(s=>s.trim()).filter(Boolean),weight:$('#em_w').value});
      m.classList.add('hidden');toast('Frontmatter saved — run Deploy to publish');go('library');
    }catch(e){toast(e.message,1);}
  };
 };
 const draw=()=>{let rows=notes.filter(n=>JSON.stringify(n).toLowerCase().includes(f.toLowerCase())).sort((a,b)=>(a[key]>b[key]?1:-1)*dir);$('#lc').textContent=rows.length+' notes';
  $('#lt').innerHTML=`<table><tr>${[['title','Title'],['section','Section'],['date','Date'],['words','Words'],['images','Img']].map(c=>`<th data-k="${c[0]}">${c[1]}</th>`).join('')}<th>Tags</th><th>Status</th><th>Actions</th></tr>${rows.map(n=>`<tr><td>${esc(n.title)}<div class="muted" style="font-size:11px">${esc(n.series.join(', '))}${n.weight<999?' · #'+n.weight:''}</div></td><td>${n.section}</td><td class="mono">${n.date}</td><td class="mono">${n.words}</td><td>${n.images}</td><td>${n.tags.map(t=>`<span class="chip">${esc(t)}</span>`).join('')}</td><td><span class="chip ${n.draft?'warn':''}">${n.draft?'draft':'live'}</span></td><td><div class="row"><button class="ghost sm" data-a="edit" data-p="${esc(n.path)}">Edit</button><button class="ghost sm" data-a="live" data-p="${esc(n.path)}" data-u="${esc(n.url)}">Live</button><button class="ghost sm" data-a="obs" data-p="${esc(n.path)}">Obsidian</button><button class="ghost sm" data-a="tog" data-p="${esc(n.path)}">Draft</button><button class="ghost sm danger" data-a="un" data-p="${esc(n.path)}">Unpublish</button></div></td></tr>`).join('')}</table>`;
  $$('#lt th[data-k]').forEach(h=>h.onclick=()=>{dir=key===h.dataset.k?-dir:1;key=h.dataset.k;draw()});
  $$('#lt [data-a]').forEach(b=>b.onclick=async()=>{const a=b.dataset.a,p=b.dataset.p;const n=notes.find(x=>x.path===p);
   if(a==='edit'&&n)openEdit(n);
   if(a==='live')open('url','https://karimabdelazizblog.tech'+b.dataset.u);if(a==='obs')open('obsidian',p);
   if(a==='tog'){const r=await api('library/toggle',{path:p});toast('Now '+r.state+' — run Deploy to apply');n.draft=r.state==='draft';draw();}
   if(a==='un'&&await confirmBox('Move this note back to Notes/_Unpublished? It disappears from the blog after the next deploy.')){await api('library/unpublish',{path:p});toast('Moved — run Deploy to apply');go('library');}});};
 $('#lq').oninput=e=>{f=e.target.value;draw()};draw();
};

R.deploy=async()=>{
 $('#view').innerHTML=`<div class="grid g2"><div class="card"><h3>Pipeline</h3><div class="row"><button class="ghost" id="d1">Sync (dry run)</button><button class="ghost" id="d2">Sync + verify</button><button class="btn" id="d3">Full deploy</button></div><div id="jo" style="margin-top:14px"></div></div>
 <div class="card"><h3>Auto-deploy watcher</h3><div class="row"><span id="ws" class="chip">…</span><span class="sp"></span><button class="ghost sm" id="w1">Start</button><button class="ghost sm" id="w2">Stop</button><button class="ghost sm" id="w3">Restart</button></div><div class="log" id="wl" style="margin-top:12px;height:300px"></div><div class="muted" id="lk" style="margin-top:6px"></div></div></div>`;
 $('#d1').onclick=()=>runJob('sync',{dry:true},$('#jo'));$('#d2').onclick=()=>runJob('sync',{},$('#jo'));$('#d3').onclick=()=>runJob('deploy',{},$('#jo'));
 const wl=async()=>{const w=await api('watcher');$('#ws').textContent=w.running?'running':'stopped';$('#ws').className='chip '+(w.running?'':'warn');$('#lk').textContent=w.lock?'Deploy lock present (.deploy.lock)':'No active deploy lock';
  const el=$('#wl');if(!el)return;el.innerHTML=w.log.map(l=>`<div class="${/\[ERROR\]/.test(l)?'e':/\[WARN\]/.test(l)?'w':/\[OK\]/.test(l)?'s':''}">${esc(l)}</div>`).join('');el.scrollTop=el.scrollHeight;};
 ['start','stop','restart'].forEach((a,i)=>$('#w'+(i+1)).onclick=async()=>{await api('watcher/ctl',{action:a});toast('Watcher '+a);wl()});
 wl();timers.push(setInterval(()=>{if(!document.hidden)wl().catch(()=>{})},2000));
};

R.health=async()=>{
 $('#view').innerHTML=`<div class="card"><div class="row"><button class="btn" id="hb">Run full site audit</button><span class="muted">Crawls the live sitemap, checks pages, images, and local content integrity.</span></div><div id="ho" style="margin-top:14px"></div></div><div id="hr"></div>`;
 $('#hb').onclick=()=>runJob('health',{},$('#ho'),j=>{if(j.status!=='ok')return;const r=j.result;
  $('#hr').innerHTML=`<div class="grid g3" style="margin-top:14px"><div class="card"><h3>Score</h3><div class="score">${r.score}</div></div><div class="card"><h3>Pages checked</h3><div class="score">${r.pages}</div></div><div class="card"><h3>Broken</h3><div class="score">${r.bad.length+r.bad_images.length}</div></div></div>
  <div class="grid g2" style="margin-top:14px"><div class="card"><h3>Problems</h3>${[...r.bad,...r.bad_images].map(x=>`<div class="chk error"><i>✗</i>${esc(x)}</div>`).join('')||'<span class="muted">No broken pages or images 🎉</span>'}</div>
  <div class="card"><h3>Content issues</h3>${r.issues.map(x=>`<div class="chk warn"><i>!</i>${esc(x)}</div>`).join('')||'<span class="muted">Clean</span>'}</div>
  <div class="card"><h3>Large images (&gt;400 KB)</h3>${r.big_images.map(x=>`<div class="row"><span class="sp mono">${esc(x.file)}</span><span class="chip warn">${x.kb} KB</span></div>`).join('')||'<span class="muted">None</span>'}</div>
  <div class="card"><h3>Slowest pages</h3>${r.slowest.map(x=>`<div class="row"><span class="sp mono">${esc(x.url.replace('https://karimabdelazizblog.tech',''))}</span><span class="chip">${x.ms} ms</span></div>`).join('')}</div></div>`;});
};

R.studio=async()=>{
 const [tpl,tags,series,imgAudit]=await Promise.all([api('templates'),api('tags'),api('series'),api('images/audit')]);
 const names=Object.keys(tags).sort((a,b)=>tags[b]-tags[a]);
 $('#view').innerHTML=`<div class="grid g2">
  <div class="card"><h3>New note from template</h3><label>Template</label><select id="nt">${tpl.map(t=>`<option>${esc(t)}</option>`).join('')}</select><label>Title</label><input id="nn" placeholder="e.g. Privilege Escalation Notes"><label>Folder (inside vault)</label><input id="nf" value="Notes"><div class="row" style="margin-top:12px"><button class="btn" id="nb">Create in Obsidian</button></div></div>
  <div class="card"><h3>Tag manager</h3><div class="tagrow"><select id="to">${names.map(n=>`<option value="${esc(n)}">${esc(n)} (${tags[n]})</option>`).join('')}</select><input id="tn" placeholder="rename / merge into..."><button class="ghost" id="tp">Preview</button><button class="btn" id="ta">Apply</button></div><div id="tr" style="margin-top:10px" class="muted"></div></div>
  <div class="card"><h3>Series planner &amp; weight order</h3><div id="spWrap"></div></div>
  <div class="card"><h3>Image audit &amp; orphan cleaner</h3>
    <div class="row" style="margin-bottom:10px"><span class="chip">${imgAudit.count} images</span><span class="chip">${(imgAudit.total_kb/1024).toFixed(1)} MB total</span><span class="chip ${imgAudit.orphans.length?'warn':''}">${imgAudit.orphans.length} unused orphans</span><span class="chip ${imgAudit.heavy.length?'warn':''}">${imgAudit.heavy.length} &gt;400 KB</span></div>
    <div id="imgList" style="max-height:200px;overflow:auto;font-size:12px">${imgAudit.orphans.length?imgAudit.orphans.slice(0,20).map(x=>`<div class="row"><span class="sp mono">${esc(x.file)}</span><span class="muted">${x.kb} KB</span></div>`).join(''):'<span class="muted">No unused orphan images found ✓</span>'}</div>
    <div class="row" style="margin-top:10px">${imgAudit.orphans.length?'<button class="ghost danger sm" id="cleanImg">Delete unused orphans</button>':''}</div>
  </div>
  <div class="card"><h3>Document builders</h3><div class="row"><button class="btn" id="b_cv">Rebuild 1-Page ATS CV</button><button class="ghost" id="b_pap">Rebuild SetChain Paper (PDF+DOCX)</button></div><div id="docJob" style="margin-top:12px"></div></div>
  <div class="card"><h3>Quick shortcuts</h3><div class="row"><button class="ghost" id="s0">Open Obsidian Vault</button><button class="ghost" id="s1">Repo folder</button><button class="ghost" id="s2">Watcher log</button><button class="ghost" id="s3">GitHub Actions</button></div></div>
 </div>`;

 $('#nb').onclick=async()=>{try{const r=await api('newnote',{template:$('#nt').value,title:$('#nn').value,folder:$('#nf').value});toast('Created '+r.path);open('obsidian',r.path)}catch(e){toast(e.message,1)}};
 const tg=async ap=>{const o=$('#to').value,n=$('#tn').value.trim();if(!n)return toast('Enter a new name',1);const r=await api('tags/rename',{old:o,new:n,apply:ap});$('#tr').innerHTML=(ap?'Updated ':'Would update ')+r.files.length+' files:<br>'+r.files.map(esc).join('<br>')};
 $('#tp').onclick=()=>tg(false);$('#ta').onclick=async()=>{if(await confirmBox('Rename this tag across all notes?'))tg(true)};

 const drawSeries=()=>{
  $('#spWrap').innerHTML=series.map((s,si)=>`<div style="margin-bottom:12px"><div class="row" style="margin-bottom:6px"><b>${esc(s.name)}</b><span class="chip">${s.notes.length} notes · ~${s.minutes}m</span></div>${s.notes.map((n,ni)=>`<div class="srow"><span class="w">#${ni+1}</span><span class="sp">${esc(n.title)}</span><span class="muted mono" style="font-size:11px">${n.words}w</span><button class="ghost sm" data-mv="${si}:${ni}:-1" ${ni===0?'disabled':''}>↑</button><button class="ghost sm" data-mv="${si}:${ni}:1" ${ni===s.notes.length-1?'disabled':''}>↓</button></div>`).join('')}</div>`).join('')||'<span class="muted">No series found.</span>';
  $$('[data-mv]').forEach(b=>b.onclick=async()=>{
    const [si,ni,d]=b.dataset.mv.split(':').map(Number);
    const arr=series[si].notes;const tmp=arr[ni];arr[ni]=arr[ni+d];arr[ni+d]=tmp;
    await api('series/reorder',{paths:arr.map(x=>x.path)});
    toast('Updated weights for '+series[si].name+' — Deploy to publish');drawSeries();
  });
 };
 drawSeries();

 if($('#cleanImg'))$('#cleanImg').onclick=async()=>{
  if(!await confirmBox(`Delete ${imgAudit.orphans.length} unused orphan image(s) from static/images/?`))return;
  const r=await api('images/clean',{files:imgAudit.orphans.map(x=>x.file)});
  toast('Removed '+r.removed+' unused images');go('studio');
 };
 $('#b_cv').onclick=()=>runJob('build-doc',{kind:'cv'},$('#docJob'));
 $('#b_pap').onclick=()=>runJob('build-doc',{kind:'paper'},$('#docJob'));
 $('#s0').onclick=()=>open('vault');$('#s1').onclick=()=>open('repo');$('#s2').onclick=()=>open('log');$('#s3').onclick=()=>open('url','https://github.com/Karim-A-37/karimabdelazizblog/actions');
};

R.settings=async()=>{
 const c=await api('config');const keys=['vault','live','repo','edge'];
 $('#view').innerHTML=`<div class="card" style="max-width:640px">${keys.map(k=>`<label>${k}</label><input id="c_${k}" value="${esc(c[k])}">`).join('')}<div class="row" style="margin-top:14px"><button class="btn" id="cs">Save</button></div></div>`;
 $('#cs').onclick=async()=>{const b={};keys.forEach(k=>b[k]=$('#c_'+k).value);await api('config',b);toast('Saved')};
};

const ACTIONS=[...PAGES.map(p=>({t:'Go to '+p[1],f:()=>go(p[0])})),{t:'Action: Deploy now',f:()=>{go('deploy');setTimeout(()=>$('#d3').click(),300)}},{t:'Action: Run site audit',f:()=>{go('health');setTimeout(()=>$('#hb').click(),300)}},{t:'Action: Rebuild 1-Page ATS CV',f:()=>{go('studio');setTimeout(()=>$('#b_cv').click(),350)}}];
let pi=0;const pal=$('#palette');
function palDraw(){const q=$('#palIn').value.toLowerCase();const it=ACTIONS.filter(a=>a.t.toLowerCase().includes(q));pi=Math.min(pi,Math.max(0,it.length-1));$('#palList').innerHTML=it.map((a,i)=>`<div class="${i===pi?'on':''}" data-i="${ACTIONS.indexOf(a)}">${esc(a.t)}</div>`).join('');$$('#palList div').forEach(d=>d.onclick=()=>{pal.classList.add('hidden');ACTIONS[d.dataset.i].f()});return it;}
document.addEventListener('keydown',e=>{
 if(e.ctrlKey&&e.key.toLowerCase()==='k'){e.preventDefault();pal.classList.toggle('hidden');$('#palIn').value='';pi=0;palDraw();$('#palIn').focus();}
 else if(e.key==='Escape'){pal.classList.add('hidden');$('#modal').classList.add('hidden');}
 else if(e.ctrlKey&&e.key==='Enter'&&cur==='publish'&&window._publish)window._publish();
 else if(!pal.classList.contains('hidden')){const it=palDraw();if(e.key==='ArrowDown'){pi=Math.min(pi+1,it.length-1);palDraw();}if(e.key==='ArrowUp'){pi=Math.max(pi-1,0);palDraw();}if(e.key==='Enter'&&it[pi]){pal.classList.add('hidden');it[pi].f();}}
});
$('#palIn').oninput=()=>{pi=0;palDraw()};
go('overview');
})();
