/** Interface Onvio isolada do restante do Hub. */
let onvioBusy = false;
function initOnvio(root) {
const $ = id => root.querySelector("#" + id);
let clients = [], version = null, files = [], missing = [], busy = false;
const api = () => new Proxy({}, {get: (_, method) => (...args) => hubNativeReady.then(native => native["onvio_" + method](...args))});
function updateSelectedCount() {
    $("selected-count").textContent = " | " + clients.filter(c => c.selected).length + " selecionados";
}
function render() {
    updateSelectedCount();
    const query = $("client-search").value.toLowerCase().trim();
    const list = $("clients-list");
    list.replaceChildren();
    for (const c of clients.filter(c => [c.name,c.cnpj,c.codigo_dominio].some(v => v.toLowerCase().includes(query)))) {
        const label = document.createElement("label");
        label.className = "client-item";
        const box = document.createElement("input");
        box.type = "checkbox"; box.checked = !!c.selected; box.disabled = busy;
        box.onchange = () => { c.selected = box.checked; updateSelectedCount(); };
        label.append(box, document.createTextNode(c.name + " - " + c.cnpj));
        list.append(label);
    }
}
function applyBase(data) {
    clients = data.clients; version = data.version; missing = [];
    $("base-status").textContent = clients.length + " clientes disponíveis";
    render();
}
async function refresh() {
    version = null; clients = []; missing = []; render();
    $("base-status").textContent = "Consultando rede...";
    try { applyBase(await api().clients()); }
    catch (e) { $("base-status").textContent = "Base indisponível. Tente atualizar novamente."; throw e; }
}
async function loadMetadata() {
    const data = await api().metadata();
    $("app-version").textContent = "Versão " + data.app_version;
    const select = $("department"), previous = select.value;
    select.replaceChildren(new Option("Selecione o departamento", ""));
    for (const name of data.departments) select.add(new Option(name,name));
    select.value = previous;
}
function mode() {
    return root.querySelector('input[name="attachment-mode"]:checked').value !== "sem_anexo";
}
function showFiles() {
    $("files-label").textContent = files.map(f => f.nome).join("\n") || "Nenhum arquivo selecionado.";
}
function lock(value) {
    busy = value;
    onvioBusy = value;
    for (const el of root.querySelectorAll("input, textarea, select, button")) el.disabled = value;
    render();
}
function action(id, fn) {
    $(id).onclick = async () => {
        if (busy) return;
        lock(true);
        try { await fn(); }
        catch(e) { alert(e.message || String(e)); }
        finally { lock(false); }
    };
}
async function followJob(initial) {
    $("execution-log").replaceChildren();
    $("execution-section").classList.remove("hidden");
        let displayed = 0;
        $("progress-bar").max = initial.total;
        $("progress-bar").value = 0;
        $("password").value = "";
        $("download-report").classList.add("hidden");
        while (true) {
            const job = await api().status();
            if (!job) throw Error("Execução indisponível.");
            const log = $("execution-log");
            for (const entry of job.logs.slice(displayed)) {
                const line = document.createElement("div");
                line.className = "log-entry log-" + entry.level;
                line.textContent = entry.message;
                log.append(line);
            }
            if (job.logs.length > displayed) log.scrollTop = log.scrollHeight;
            displayed = job.logs.length;
            $("progress-bar").value = job.done;
            const state = {executando:"Processando", concluido:"Finalizado", erro:"Interrompido"}[job.status];
            $("progress").textContent = state + " — " + job.done + "/" + job.total + " clientes";
            if (job.status !== "executando") {
                $("download-report").classList.remove("hidden");
                await api().clear_files(); files=[]; showFiles();

                break;
            }
            await new Promise(resolve => setTimeout(resolve, 1000));
        }
}
async function initialize() {
    action("refresh", refresh);
    $("toggle-clients").onclick = () => {
        const hidden = $("clients-content").classList.toggle("hidden");
        $("toggle-clients").textContent = hidden ? "▼ Exibir clientes" : "▲ Ocultar clientes";
    };
    $("client-search").oninput = render;
    $("select-all").onclick = () => {
        const mark = !clients.every(c => c.selected);
        clients.forEach(c => c.selected = mark); render();
    };
    for (const radio of root.querySelectorAll('input[name="attachment-mode"]')) {
        radio.onchange = () => $("attachments-section").classList.toggle("hidden", !mode());
    }
    action("import-clients", async () => {
        const data = await api().import_clients();
        if (!data) return;
        applyBase(data);
        const found = new Set(data.found);
        clients.forEach(c => c.selected = found.has(c.codigo_dominio));
        missing = data.missing; render();
        alert(found.size + " encontrados; " + missing.length + " não cadastrados.");
    });
    action("select-files", async () => { files.push(...await api().attachments()); showFiles(); });
    action("clear-all", async () => {
        await api().clear_files(); files = []; missing = []; showFiles();
        for (const id of ["email","password","subject","description","department","client-search"]) $(id).value = "";
        clients.forEach(c => c.selected = false); render();
        $("execution-section").classList.add("hidden");
        $("execution-log").replaceChildren();
        $("progress").textContent = "Aguardando processamento.";
        $("progress-bar").value = 0;
        $("download-report").classList.add("hidden");
    });
    action("download-report", () => api().report());
    $("shutdown").onclick = () => { if (!busy) openDepartment("Geral"); };
    action("send", async () => {
        const required = {
            email: "Informe o e-mail.",
            password: "Informe a senha.",
            subject: "Informe o assunto.",
            description: "Informe a descrição.",
            department: "Selecione o departamento responsável antes de enviar as solicitações."
        };
        for (const [id, message] of Object.entries(required)) {
            if (!$(id).value.trim()) throw Error(message);
        }
        if (mode() && !files.length) throw Error("Selecione os anexos.");
        if (!version) throw Error("Atualize a base oficial antes de enviar.");
        const codes = clients.filter(c => c.selected).map(c => c.codigo_dominio);
        if (!codes.length) throw Error("Selecione clientes.");
        if (!confirm("Enviar solicitações para " + codes.length + " clientes?")) return;
        const data = {version, codes, missing, with_attachments:mode(), files:mode()?files.map(f=>f.id):[]};
        for (const key of ["email","password","subject","description","department"]) data[key] = $(key).value;
        await api().start(data);
        $("password").value = "";
        $("execution-log").replaceChildren();
        $("execution-section").classList.remove("hidden");
        await followJob(await api().status());
    });
    lock(true);
    try { await loadMetadata(); const previous = await api().status(); if (previous) await followJob(previous); await refresh(); } catch(e) { $("base-status").textContent = "Base indisponível. Tente atualizar novamente."; }
    finally { lock(false); }
}
initialize();
}
