const $=id=>document.getElementById(id);let path='',session=null,cursor=0,state='idle',history=[],live=true,currentLine=0,breaks=new Set(),performanceData=null,previous={},busy=false;
let diagnostic=null;
const activeState=value=>['running','paused','waiting_input'].includes(value);
function updateConsoleActions(){
    $('diagnostic-location').disabled=activeState(state)||!diagnostic;
    $('reset-demo-data').disabled=activeState(state);
}
async function showDiagnostic(){
    if(!diagnostic||activeState(state))return;
    const {source,line,column,source_text}=diagnostic;
    if (typeof source_text==='string') showSnapshot(source,source_text,line,column);
    else { await load(shortPath(source)); editor.jump(line,column); }
    view('code');
    status(state);
}
$('diagnostic-location').onclick=()=>showDiagnostic().catch(error=>log(error.message));
$('reset-demo-data').onclick=async()=>{
    if(activeState(state)||!confirm('重置演示任务？下次启动将重新载入示例任务。'))return;
    $('reset-demo-data').disabled=true;
    try{
        await api('/api/demo-data/reset',{});
        log('演示任务已重置。');
    }catch(error){log(error.message)}
    finally{updateConsoleActions()}
};
const labels={idle:'就绪',running:'运行中',paused:'已暂停',waiting_input:'等待输入',finished:'已结束',failed:'失败',stopped:'已停止'};
async function api(url,data){const response=await fetch(url,data?{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(data)}:{});const value=await response.json();if(!response.ok)throw Error(value.error||'请求失败');return value}
function log(text){$('output').textContent+=text+'\n';$('output').scrollTop=$('output').scrollHeight}
function status(value){state=value;updateConsoleActions();$('state').textContent=labels[value]||value;const active=['running','paused','waiting_input'].includes(value);editor.readOnly(active || loading || snapshot || launching || saving || !path);
    $('entry').disabled = active || launching;
    $('new-file').disabled = active || launching || saving;
    $('save').disabled = active || snapshot || launching || saving || !path;
    $('run').disabled=active||loading||launching||saving||(!editingPath&&!$('entry').value);$('debug').disabled=$('run').disabled||$('engine').value==='vm';$('engine').disabled=active;$('stop').disabled=!active;$('input').disabled=value!=='waiting_input';document.querySelectorAll('[data-command]').forEach(b=>b.disabled=value!=='paused'||!live);$('mode-note').textContent=$('engine').value==='vm'?'VM：支持运行与反汇编；源码步进使用 AST。':live?'实时观察 · '+(labels[value]||value):'历史快照 · 不改变执行状态';$('status-detail').textContent=shortPath(path)+' · '+$('engine').value.toUpperCase()+' · '+(labels[value]||value)}
function showEvent(index){const event=history[index];if(!event)return;if(typeof event.source_text==='string') showSnapshot(event.source,event.source_text,event.line);live=index===history.length-1;currentLine=event.line;$('event-label').textContent='#'+event.id+' · '+event.kind+(live?' · 实时':' · 历史');$('variables').replaceChildren();event.scopes.forEach((scope,i)=>{const d=document.createElement('details');d.open=i===0;const summary=document.createElement('summary');summary.textContent=i===0?'当前环境':'外层环境 '+i;d.append(summary);for(const [k,v]of Object.entries(scope)){if(v==='<NativeFunction>')continue;const p=document.createElement('pre');p.textContent=k+' = '+JSON.stringify(v);if(JSON.stringify(previous[k])!==JSON.stringify(v))p.className='changed';d.append(p)}$('variables').append(d)});previous=event.scopes[0];$('stack').replaceChildren();event.stack.forEach(frame=>{const b=document.createElement('button');b.textContent=frame.function+' · '+frame.source.split(/[\\/]/).pop()+':'+frame.line;b.onclick=()=>log('调用点：'+frame.source+':'+frame.line);$('stack').append(b)});if(!event.stack.length)$('stack').textContent='顶层';status(state)}
function appendEvents(events){history.push(...events);$('replay').max=Math.max(0,history.length-1);$('replay').value=history.length-1;if(live&&events.length)showEvent(history.length-1)}
async function start(mode) {
    if (launching || saving || loading || activeState(state)) return;
    const entry = $('entry').value || editingPath;
    if (mode !== 'checks' && !project.files.includes(entry)) throw Error('请先选择项目中的运行入口');
    launching = true;
    status(state);
    try {
        for (const name of tabs.keys()) await saveTab(name);
        const result = await api('/api/session',{mode,path:entry || 'main.zzj',engine:$('engine').value,breakpoints:[...breaks]});
        diagnostic=null;
        $('output').textContent='';
        history=[]; previous={}; live=true; cursor=0;
        $('modules').textContent='—';
        session=result.id;
        if(mode==='debug') view('debug');
        status('running');
    } finally { launching=false; status(state); }
}
async function control(type,value){if(!session)return;await api('/api/control',{id:session,type,value})}
async function poll(){if(!session||busy)return;busy=true;try{const pollingId=session;const result=await api('/api/events?id='+pollingId+'&after='+cursor);if(session!==pollingId)return;for(const e of result.events){cursor=e.sequence+1;if(e.kind==='stdout')log(e.text);if(e.kind==='diagnostic'){log(e.text);if(e.source&&e.line){diagnostic=e;updateConsoleActions()}}if(e.kind==='state'){status(e.state);if(e.prompt){$('prompt').textContent=e.prompt;$('input').focus()}}if(e.kind==='paused'){status('paused');appendEvents(e.events);}if(e.kind==='trace')appendEvents(e.events);if(e.kind==='modules'){$('modules').textContent=e.paths.map(p=>p.split(/[\\/]/).slice(-2).join('/')).join('\n')||'无导入模块'}}}catch(e){log(e.message)}finally{busy=false}}
// Install all preselected breakpoints once at the initial pause, then keep command state separate.

async function pollSafe(){await poll()}
function renderTree(value,parent){if(value&&typeof value==='object'){const d=document.createElement('details');const s=document.createElement('summary');s.textContent=value.type||'列表 / 字段';d.append(s);if(value.line)s.onclick=()=>{view('code');editor.jump(value.line)};for(const [k,v]of Object.entries(value)){const wrapper=document.createElement('div');wrapper.style.marginLeft='12px';const label=document.createElement('span');label.textContent=k+': ';wrapper.append(label);renderTree(v,wrapper);d.append(wrapper)}parent.append(d)}else parent.append(document.createTextNode(String(value)))}
async function inspect(){const result=await api('/api/inspect',{path,source:editor.text});$('ast').replaceChildren();renderTree(result.ast,$('ast'));$('bytecode').textContent=result.bytecode;view('structure')}
function view(name){document.body.dataset.view=name;document.querySelectorAll('nav button').forEach(b=>b.classList.toggle('active',b.dataset.view===name));$('editor-panel').hidden=!['code','debug'].includes(name);$('structure-panel').hidden=name!=='structure';$('checks-panel').hidden=name!=='checks'}
function renderPerformance(){if(!performanceData)return;const metric=$('metric').value;const table=document.createElement('table');const head=table.insertRow();['任务 / '+metric,'AST 中位 ms','VM 中位 ms','Python 中位 ms'].forEach(t=>{const th=document.createElement('th');th.textContent=t;head.append(th)});for(const [name,data]of Object.entries(performanceData.workloads)){const r=table.insertRow();r.insertCell().textContent=name;const s=data[metric].summary;const max=Math.max(...Object.values(s).map(v=>v.median_ms));for(const engine of ['ast','vm','python']){const cell=r.insertCell();cell.textContent=s[engine].median_ms.toFixed(3);const bar=document.createElement('div');bar.className='bar '+engine;bar.style.width=Math.max(1,s[engine].median_ms/max*100)+'%';cell.append(bar)}}$('performance').replaceChildren(table);$('performance-meta').textContent='保存结果：'+performanceData.timestamp+' · '+performanceData.revision.slice(0,7)+' · 每项预热 3 次，测量 10 次。VM 首版较慢，保留 AST 默认引擎。'}
document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>view(b.dataset.view));$('run').onclick=()=>start('run').catch(e=>log(e.message));$('debug').onclick=()=>{view('debug');start('debug').catch(e=>log(e.message))};$('checks').onclick=()=>start('checks').catch(e=>log(e.message));$('stop').onclick=()=>control('stop').catch(e=>log(e.message));$('inspect').onclick=$('refresh-structure').onclick=()=>inspect().catch(e=>log(e.message));$('clear').onclick=()=>{$('output').textContent='';diagnostic=null;updateConsoleActions()};$('engine').onchange=()=>status(state);$('metric').onchange=renderPerformance;$('projector').onclick=()=>{document.body.classList.toggle('projector');};document.querySelectorAll('[data-command]').forEach(b=>b.onclick=()=>control('command',b.dataset.command).catch(e=>log(e.message)));$('input-form').onsubmit=e=>{e.preventDefault();control('input',$('input').value).then(()=>$('input').value='').catch(e=>log(e.message))};$('replay').oninput=()=>showEvent(Number($('replay').value));$('live').onclick=()=>showEvent(history.length-1);$('export').onclick=()=>{const a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(history,null,2)],{type:'application/json'}));a.download='zzj-trace.json';a.click();URL.revokeObjectURL(a.href)};$('import').onchange=async e=>{try{const value=JSON.parse(await e.target.files[0].text());if(!Array.isArray(value)||value.some(v=>!Array.isArray(v.scopes)||!Array.isArray(v.stack)))throw Error('记录格式无效');history=[];appendEvents(value)}catch(error){log(error.message)}};
async function init(){
    await initWorkspace();
    view('code');
    status('idle');
    setInterval(pollSafe,250);
    performanceData=await api('/api/performance');
    renderPerformance();
}
init().catch(fail);
