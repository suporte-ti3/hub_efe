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

/** @param {string} name - Nome do departamento. */
function openDepartment(name) {
    if (onvioBusy) return;
    ++navigationVersion;
    const content = document.getElementById("sectionContent");
    document.getElementById("sectionTitle").textContent = name;
    const back = document.createElement("button");
    back.className = "backButton";
    back.textContent = "← Voltar ao catálogo";
    back.addEventListener("click", () => navigateTo("catalogo"));
    const message = document.createElement("div");
    message.className = "emptyState";
    message.textContent = "As ferramentas deste departamento serão integradas futuramente.";
    if (name === "Geral") {
        const card = document.createElement("button");
        card.className = "backButton";
        card.textContent = "Onvio Solicitações Gerais";
        card.onclick = openOnvio;
        content.replaceChildren(back, card);
    } else content.replaceChildren(back, message);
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
