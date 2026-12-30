/** HUB EFE — navigation.js: carregamento dos fragmentos HTML. */

// ==================================================
// 1. SEÇÕES E ESTADO
// ==================================================

const sections = {
    catalogo: "Catálogo",
    recentes: "Recentes",
    uso: "Uso",
    duvidas: "Dúvidas",
    suporte: "Suporte",
    configuracoes: "Configurações"
};

let navigationVersion = 0;

// ==================================================
// 2. NAVEGAÇÃO PRINCIPAL
// ==================================================

/** @param {string} section - Identificador da seção. */
async function navigateTo(section) {
    if (onvioBusy || dasBusy || xmlBusy) { alert('Aguarde a operação terminar.'); return; }
    if (!Object.hasOwn(sections, section)) return;
    const version = ++navigationVersion;
    const content = document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent = sections[section];
    document.querySelectorAll("[data-section]").forEach(button => {
        if (button.dataset.section === section) {
            button.setAttribute("aria-current", "page");
        } else {
            button.removeAttribute("aria-current");
        }
    });
    content.textContent = "Carregando...";
    try {
        const response = await fetch("html/hub/" + section + ".html");
        if (!response.ok) throw new Error("HTTP " + response.status);
        const html = await response.text();
        if (version === navigationVersion) {
            content.innerHTML = html;

            if (section === "configuracoes") {
                syncSettingsControls();
            } else if (section === "suporte") {
                initTulio();
            }
        }
    } catch (error) {
        if (version === navigationVersion) {
            content.textContent = "Não foi possível carregar a seção. Abra o Hub por um servidor local, como o Live Server.";
        }
        console.error(error);
    }
}

// ==================================================
// 3. CATÁLOGO
// ==================================================

/** Registro das automações disponíveis por departamento. */
const departmentAutomations = {
    "Tributário": [{ id: "movimentacao_das_pgdas", name: "Movimentação de Pastas - DAS PGDAS", open: openDas }],
    Geral: [
        { id: "onvio_solicitacoes_gerais", name: "Onvio Solicitações Gerais", open: openOnvio },
        { id: "onvio_alerta_pendencias", name: "Onvio Alerta de Pendências", open: openAlertMonitor },
        { id: "organizador_xml_servicos", name: "Organizador de XMLs — Serviços Prestados", open: openXml }
    ]
};

/** @param {string} name - Nome do departamento. */
function openDepartment(name) {
    if (onvioBusy || dasBusy || xmlBusy) return;
    ++navigationVersion;
    const content = document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent = name;

    const page = document.createElement("div");
    page.className = "automationCatalog";
    const toolbar = document.createElement("div");
    toolbar.className = "automationToolbar";
    const back = document.createElement("button");
    back.className = "backButton";
    back.textContent = "← Voltar ao catálogo";
    back.onclick = () => navigateTo("catalogo");

    const entries = departmentAutomations[name] || [];
    let usage = {};
    const search = document.createElement("input");
    search.type = "search";
    search.className = "automationSearch";
    search.placeholder = "Pesquisar ferramentas e automações...";
    search.setAttribute("aria-label", "Pesquisar automações");
    const sort = document.createElement("select");
    sort.className = "automationSort";
    sort.setAttribute("aria-label", "Ordenar automações");
    for (const [value, label] of [["az","A/Z"],["za","Z/A"],["recent","Último uso"],["old","Menos recentes"]]) {
        sort.add(new Option(label, value));
    }
    const filters = document.createElement("div");
    filters.className = "automationFilters";
    filters.append(search, sort);
    const normalize = value => value.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
    const list = document.createElement("div");
    list.className = "automationList";

    /** Atualiza a lista conforme a ordenação escolhida. */
    function render() {
        list.replaceChildren();
        if (!entries.length) {
            const message = document.createElement("div");
            message.className = "emptyState";
            message.textContent = "As ferramentas deste departamento serão integradas futuramente.";
            list.append(message);
            return;
        }
        const query = normalize(search.value.trim());
        const ordered = entries.filter(entry => normalize(entry.name).includes(query)).sort((a, b) => {
            const alphabetical = a.name.localeCompare(b.name, "pt-BR");
            if (sort.value === "az") return alphabetical;
            if (sort.value === "za") return -alphabetical;
            const first = usage[a.id] || 0, second = usage[b.id] || 0;
            if (!first || !second) return Number(!first) - Number(!second) || alphabetical;
            return (sort.value === "recent" ? second - first : first - second) || alphabetical;
        });
        if (!ordered.length) {
            const message = document.createElement("div");
            message.className = "emptyState";
            message.textContent = "Nenhuma ferramenta encontrada.";
            list.append(message);
        }
        for (const entry of ordered) {
            const card = document.createElement("button");
            card.className = "automationCard";
            card.type = "button";
            const icon = document.createElement("span");
            icon.className = "departmentIcon";
            icon.innerHTML = '<svg class="hubIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="7" width="16" height="13" rx="3"/><path d="M12 7V3m-3 0h6M2 12v4m20-4v4M9 12h.01M15 12h.01M9 16h6"/></svg>';
            const label = document.createElement("span");
            label.className = "automationName";
            const title = document.createElement("span");
            title.textContent = entry.name;
            const last = document.createElement("small");
            last.className = "automationLastUse";
            last.textContent = usage[entry.id] ? "Último acesso: " + new Date(usage[entry.id]).toLocaleString("pt-BR") : "Ainda não utilizada";
            label.append(title, last);
            const arrow = document.createElement("span");
            arrow.className = "automationArrow";
            arrow.textContent = "›";
            arrow.setAttribute("aria-hidden", "true");
            card.append(icon, label, arrow);
            card.onclick = entry.open;
            list.append(card);
        }
    }

    sort.onchange = render;
    search.oninput = render;
    toolbar.append(back);
    page.append(toolbar, filters, list);
    content.replaceChildren(page);
    render();
    hubNativeReady.then(api => api.load_automation_usage()).then(result => {
        if (result.success && page.isConnected) { usage = result.data; render(); }
    }).catch(error => console.warn("Histórico indisponível", error));
}

/** Carrega a automação dentro da área central. */
async function openOnvio() {
    const version = ++navigationVersion;
    const content = document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent = "Onvio Solicitações Gerais";
    content.textContent = "Carregando automação...";
    try {
        const response = await fetch("html/automacoes/onvio_solicitacoes_gerais/index.html");
        if (!response.ok) throw Error("HTTP " + response.status);
        const html = await response.text();
        if (version !== navigationVersion) return;
        content.innerHTML = html;
        initOnvio(content.querySelector(".onvioPage"));
        hubNativeReady.then(api => api.record_automation_usage("onvio_solicitacoes_gerais")).then(result => {
            if (!result.success) console.warn(result.message);
        }).catch(error => console.warn("Histórico indisponível", error));
    } catch (error) { if (version === navigationVersion) content.textContent = "Não foi possível abrir a automação."; }
}

/** Abre a interface de movimentação DAS-PGDAS. */
async function openDas() {
    if (onvioBusy || dasBusy || xmlBusy) return;
    const version=++navigationVersion, content=document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent="Movimentação de Pastas - DAS PGDAS";
    content.textContent="Carregando automação...";
    try {
        const response=await fetch("html/automacoes/movimentacao_das_pgdas/index.html");
        if(!response.ok) throw Error("HTTP "+response.status);
        const html=await response.text();
        if(version!==navigationVersion)return;
        content.innerHTML=html;
        initDas(content.querySelector(".dasPage"));
        hubNativeReady.then(api=>api.record_automation_usage("movimentacao_das_pgdas")).catch(console.warn);
    } catch(error){if(version===navigationVersion)content.textContent="Não foi possível abrir a automação.";}
}

/** Abre o monitor visual, sem executar a rotina externa. */
async function openAlertMonitor() {
    if (onvioBusy || dasBusy || xmlBusy) return;
    const version = ++navigationVersion;
    const content = document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent = "Onvio Alerta de Pendências";
    content.textContent = "Carregando monitor...";
    try {
        const response = await fetch("html/automacoes/onvio_alerta_pendencias/index.html");
        if (!response.ok) throw Error("HTTP " + response.status);
        const html = await response.text();
        if (version !== navigationVersion) return;
        content.innerHTML = html;
        initAlertMonitor(content.querySelector(".alertMonitor"));
        hubNativeReady.then(api => api.record_automation_usage("onvio_alerta_pendencias")).catch(console.warn);
    } catch (error) {
        if (version === navigationVersion) content.textContent = "Não foi possível abrir o monitor.";
    }
}

async function openXml(){
    if(onvioBusy||dasBusy||xmlBusy)return;
    const version=++navigationVersion,content=document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent="Organizador de XMLs — Serviços Prestados";
    content.textContent="Carregando automação...";
    try{const response=await fetch("html/automacoes/organizador_xml_servicos/index.html");if(!response.ok)throw Error("HTTP "+response.status);const html=await response.text();if(version!==navigationVersion)return;content.innerHTML=html;initXml(content.querySelector(".xmlPage"));hubNativeReady.then(api=>api.record_automation_usage("organizador_xml_servicos")).catch(console.warn);}catch(error){if(version===navigationVersion)content.textContent="Não foi possível abrir a automação.";}
}
