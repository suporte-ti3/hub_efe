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
    if (onvioBusy) { alert('Aguarde a operação do Onvio terminar.'); return; }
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
    Geral: [
        { name: "Onvio Solicitações Gerais", open: openOnvio }
    ]
};

/** @param {string} name - Nome do departamento. */
function openDepartment(name) {
    if (onvioBusy) return;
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
    let ascending = true;
    const sort = document.createElement("button");
    sort.className = "automationSort";
    sort.disabled = entries.length < 2;
    const list = document.createElement("div");
    list.className = "automationList";

    /** Atualiza a lista conforme a ordenação escolhida. */
    function render() {
        sort.textContent = ascending ? "A/Z ↓" : "Z/A ↓";
        sort.title = ascending ? "Ordem crescente — inverter" : "Ordem decrescente — inverter";
        sort.setAttribute("aria-label", sort.title);
        list.replaceChildren();
        if (!entries.length) {
            const message = document.createElement("div");
            message.className = "emptyState";
            message.textContent = "As ferramentas deste departamento serão integradas futuramente.";
            list.append(message);
            return;
        }
        const ordered = [...entries].sort((a, b) =>
            a.name.localeCompare(b.name, "pt-BR") * (ascending ? 1 : -1));
        for (const entry of ordered) {
            const card = document.createElement("button");
            card.className = "automationCard";
            card.type = "button";
            const icon = document.createElement("span");
            icon.className = "departmentIcon";
            icon.innerHTML = '<svg class="hubIcon" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="4" y="7" width="16" height="13" rx="3"/><path d="M12 7V3m-3 0h6M2 12v4m20-4v4M9 12h.01M15 12h.01M9 16h6"/></svg>';
            const label = document.createElement("span");
            label.className = "automationName";
            label.textContent = entry.name;
            const arrow = document.createElement("span");
            arrow.className = "automationArrow";
            arrow.textContent = "›";
            arrow.setAttribute("aria-hidden", "true");
            card.append(icon, label, arrow);
            card.onclick = entry.open;
            list.append(card);
        }
    }

    sort.onclick = () => { ascending = !ascending; render(); };
    toolbar.append(back, sort);
    page.append(toolbar, list);
    content.replaceChildren(page);
    render();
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
    } catch (error) { if (version === navigationVersion) content.textContent = "Não foi possível abrir a automação."; }
}
