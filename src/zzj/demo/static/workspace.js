const tabs = new Map();
let editingPath = '', loading = false;
let project, editor, snapshot = false, launching = false, saving = false, navigation = 0;
const fileName = name => name.split('/').at(-1);
const shortPath = name => {
    const full = name.replaceAll('\\','/');
    return project && full.startsWith(project.root + '/') ? full.slice(project.root.length + 1) : full;
};
const absolute = name => project.root + '/' + name;
const fail = error => log(error.message);
function button(label, action, title) {
    const el = document.createElement('button');
    el.textContent = label;
    el.title = title || label;
    el.onclick = () => Promise.resolve().then(action).catch(fail);
    return el;
}
function renderTabs() {
    const nodes = [];
    for (const [name, tab] of tabs) {
        const group = document.createElement('span');
        group.className = 'tab' + (!snapshot && name === path ? ' active' : '');
        group.append(button(fileName(name) + (tab.dirty ? ' ●' : ''), () => load(name), name),
            button('×', () => closeTab(name), '关闭 '+name));
        nodes.push(group);
    }
    $('tabs').replaceChildren(...nodes);
    for (const file of document.querySelectorAll('.file'))
        file.classList.toggle('selected', file.dataset.path === path);
}
function syncTab() {
    if (snapshot || !tabs.has(path)) return;
    const tab = tabs.get(path);
    tab.state = editor.state;
    tab.dirty = editor.text !== tab.original;
}
function activate(name, content, isSnapshot=false) {
    syncTab();
    path = name;
    snapshot = isSnapshot;
    if (!snapshot) editingPath = name;
    editor.open(content);
    $('filename').textContent = name + (snapshot ? ' · 执行快照' : '');
    editor.readOnly(snapshot || activeState(state) || launching || saving || !path);
    renderTabs();
    status(state);
}
async function load(name) {
    const ticket = ++navigation;
    loading = false;
    if (!tabs.has(name)) {
        loading = true;
        status(state);
        let text;
        try { ({text} = await api('/api/source?path='+encodeURIComponent(name))); }
        finally {
            if (ticket === navigation) { loading = false; status(state); }
        }
        if (ticket !== navigation) return;
        tabs.set(name, {original:text, state:text, dirty:false});
    }
    if (path !== name || snapshot || typeof tabs.get(name).state === 'string')
        activate(name, tabs.get(name).state);
    status(state);
    view('code');
    editor.focus();
}
function showSnapshot(source, text, line, column=1) {
    ++navigation;
    loading = false;
    const name = shortPath(source);
    if (!snapshot || path !== name || editor.text !== text) activate(name, text, true);
    editor.jump(line, column);
}
async function closeTab(name) {
    if (launching || saving) return;
    if (tabs.get(name).dirty && !confirm('放弃 '+name+' 的未保存修改？')) return;
    tabs.delete(name);
    if (path === name && !snapshot) {
        const next = tabs.keys().next().value;
        if (next) await load(next);
        else activate('', '');
    }
    renderTabs();
}
async function saveTab(name) {
    syncTab();
    const tab = tabs.get(name);
    if (!tab?.dirty) return;
    const text = tab.state.doc.toString();
    try { await api('/api/save', {path:name, original:tab.original, text}); }
    catch (error) { throw Error(name+' 保存失败：'+error.message); }
    tab.original = text;
    tab.dirty = tab.state.doc.toString() !== text;
    renderTabs();
}
async function saveCurrent() {
    if (saving || launching || snapshot || activeState(state)) return;
    saving = true;
    status(state);
    try { await saveTab(path); }
    finally { saving = false; status(state); }
}
function renderProject() {
    const root = $('files');
    root.replaceChildren();
    const folders = new Map([['',root]]);
    const entry = $('entry').value;
    $('entry').replaceChildren(new Option('当前文件',''));
    for (const name of project.files) {
        const parts = name.split('/');
        let parent = root, prefix = '';
        for (const part of parts.slice(0,-1)) {
            prefix += part + '/';
            if (!folders.has(prefix)) {
                const folder = document.createElement('details');
                const label = document.createElement('summary');
                label.textContent = part;
                folder.open = name.startsWith('app/') || project.files.length < 20;
                folder.append(label);
                parent.append(folder);
                folders.set(prefix,folder);
            }
            parent = folders.get(prefix);
        }
        const el = button(fileName(name), () => load(name), name);
        el.className = 'file';
        el.dataset.path = name;
        parent.append(el);
        $('entry').add(new Option(name,name));
    }
    $('entry').value = entry;
    renderTabs();
}
async function newFile() {
    const name = prompt('新文件的项目相对路径（使用已有目录）', 'untitled.zzj')?.trim().replaceAll('\\','/');
    if (!name) return;
    if (!name.endsWith('.zzj') || name.split('/').some(p => !p || p==='.' || p==='..') || name.includes(':'))
        throw Error('请输入项目内的 .zzj 相对路径');
    await api('/api/save', {path:name,text:'',create:true});
    project.files.push(name);
    project.files.sort();
    renderProject();
    await load(name);
}
async function initWorkspace() {
    project = await api('/api/workspace');
    $('project-name').textContent = project.name;
    editor = ZZJEditor.mount($('editor'), {
        marked: line => breaks.has(absolute(path)+':'+line),
        toggle(line) {
            if (!path || snapshot && state !== 'paused') return;
            const key = absolute(path)+':'+line;
            const remove = breaks.has(key);
            if (remove) breaks.delete(key); else breaks.add(key);
            editor.refresh();
            if (state==='paused') control('command',(remove?'delete ':'break ')+'"'+key+'"').catch(fail);
        },
        changed() { syncTab(); renderTabs(); }
    });
    renderProject();
    const initial = ['main.zzj','app/main.zzj'].find(n => project.files.includes(n));
    $('entry').value = initial || '';
    if (initial || project.files.length) await load(initial || project.files[0]);
    $('entry').onchange = () => status(state);
    $('new-file').onclick = () => newFile().catch(fail);
    $('save').onclick = () => saveCurrent().catch(fail);
    window.addEventListener('beforeunload', event => {
        if ([...tabs.values()].some(tab => tab.dirty)) { event.preventDefault(); event.returnValue=''; }
    });
    document.addEventListener('keydown', event => {
        if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase()==='s') {
            event.preventDefault();
            saveCurrent().catch(fail);
        }
        if (event.key==='F5') {
            event.preventDefault();
            const mode = event.ctrlKey || $('engine').value==='vm' ? 'run' : 'debug';
            start(mode).catch(fail);
        }
    });
}
