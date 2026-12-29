/**
 * HUB EFE — suporte.js
 * Atendimento determinístico e editor de árvore de conhecimento.
 * Nesta etapa, a persistência é local e não contém dados sensíveis.
 */

// ==================================================
// 1. ESTADO E PERSISTÊNCIA
// ==================================================

const tulioStorageKey = "hub-efe.tulio.v2";
const tulioLegacyKey = "hub-efe.tulio.v1";
const tulioDefaultBot = {
    "name": "Túlio, o TI",
    "messages": {
        "saudacao": "Olá, tudo bem? Em que posso te ajudar?",
        "despedida": "Foi um prazer atendê-lo, até a próxima. 😁🖐️"
    }
};
let tulioBot = tulioDefaultBot;
let tulioNodes = [];
let tulioPath = ["root"];
let tulioEditing = null;
let tulioFeedback = null;
let tulioRetries = [];
let tulioNewParent = "root";
const tulioSupportHint = "Se as opções acima não correspondem ou resolvem o que você precisa, você pode abrir uma solicitação de suporte no app de suporte. Abra-o instantaneamente no botão no final da página. 😊";

/** @param {string} id - Identificador do elemento da seção. */
function tulioElement(id) {
    return document.getElementById(id);
}

/** @param {string} id - Identificador do conhecimento. */
function tulioNode(id) {
    return tulioNodes.find(node => node.id === id);
}

/** @param {string} id - Identificador da categoria pai. */
function tulioChildren(id) {
    return tulioNodes.filter(node => node.parent === id);
}

/**
 * Valida a árvore: IDs únicos, raiz única, pais válidos e ausência de ciclos.
 * @param {Array} nodes - Registros a validar.
 * @returns {boolean}
 */
function tulioValid(nodes) {
    if (!Array.isArray(nodes) || !nodes.length) return false;

    const map = new Map();

    for (const node of nodes) {
        if (!node || typeof node.id !== "string" || !node.id ||
            map.has(node.id) || !["category", "answer"].includes(node.type) ||
            typeof node.title !== "string" || !node.title.trim() ||
            typeof node.message !== "string" || !node.message.trim()) return false;

        map.set(node.id, node);
    }

    const root = map.get("root");
    if (!root || root.parent !== null || root.type !== "category") return false;

    for (const node of nodes) {
        if (node.id === "root") continue;

        const visited = new Set([node.id]);
        let parent = map.get(node.parent);

        while (parent && parent.type === "category" && !visited.has(parent.id)) {
            if (parent.id === "root") break;
            visited.add(parent.id);
            parent = map.get(parent.parent);
        }

        if (!parent || parent.id !== "root") return false;
    }

    return true;
}

// ==================================================
// 2. FORMATO JSON E MIGRAÇÃO
// ==================================================

/**
 * Converte o JSON hierárquico em registros internos para o editor.
 * @param {object} data - Base de conhecimento organizada por categorias.
 * @returns {Array} Registros internos, com referências aos pais.
 */
function tulioDecode(data) {
    if (!data || typeof data.bot?.name !== "string" ||
        typeof data.bot?.messages?.saudacao !== "string" ||
        typeof data.bot?.messages?.despedida !== "string" ||
        !Array.isArray(data.system?.master_categories)) {
        throw new Error("Formato JSON inválido.");
    }

    const nodes = [{
        id: "root", parent: null, type: "category",
        title: "Menu inicial", message: data.bot.messages.saudacao
    }];

    function visit(options, parent) {
        for (const item of options) {
            const category = Array.isArray(item.options);
            const answer = Array.isArray(item.response);

            if (category === answer || (answer &&
                (!item.response.length || !item.response.every(line => typeof line === "string")))) {
                throw new Error("Categoria ou orientação inválida.");
            }

            nodes.push({
                id: item.id,
                parent,
                type: category ? "category" : "answer",
                title: item.title,
                message: category ? item.message : item.response.join("\n")
            });

            if (category) visit(item.options, item.id);
        }
    }

    visit(data.system.master_categories, "root");
    if (!tulioValid(nodes)) throw new Error("Árvore de conhecimento inválida.");
    return nodes;
}

/**
 * Organiza os registros internos em uma árvore legível para armazenamento.
 * @returns {object} Base com personalidade e conhecimento separados.
 */
function tulioEncode() {
    function branch(parent) {
        return tulioChildren(parent).map(node => {
            const item = { id: node.id, title: node.title };

            if (node.type === "category") {
                item.message = node.message;
                item.options = branch(node.id);
            } else {
                item.response = node.message.split("\n");
            }

            return item;
        });
    }

    return {
        bot: {
            ...tulioBot,
            messages: { ...tulioBot.messages, saudacao: tulioNode("root").message }
        },
        system: { master_categories: branch("root") }
    };
}

/** Carrega a base local e migra registros da versão anterior sem apagá-los. */
async function initTulio() {
    const page = tulioElement("tulioPage");

    try {
        let saved = null;
        let legacy = null;

        try {
            saved = JSON.parse(localStorage.getItem(tulioStorageKey) || "null");
            legacy = JSON.parse(localStorage.getItem(tulioLegacyKey) || "null");
        } catch (error) {
            console.warn("Base local indisponível.", error);
        }

        let nodes;
        let bot = tulioDefaultBot;
        let migrated = false;

        if (saved !== null) {
            nodes = tulioDecode(saved);
            bot = saved.bot;
        } else if (tulioValid(legacy)) {
            nodes = legacy;
            migrated = true;
        } else {
            const response = await fetch("data/tulio-knowledge.json");
            if (!response.ok) throw new Error("Falha ao carregar a base inicial.");
            const data = await response.json();
            nodes = tulioDecode(data);
            bot = data.bot;
        }

        // Evita atualizar uma seção que já foi substituída pela navegação.
        if (tulioElement("tulioPage") !== page) return;

        tulioNodes = nodes;
        tulioBot = bot;
        tulioPath = ["root"];
        tulioFeedback = null;
        tulioRetries = [];
        tulioNewParent = "root";
        tulioEditing = null;
        page.querySelector(".tulioHeader h2").textContent = tulioBot.name;

        if (migrated) {
            try {
                localStorage.setItem(tulioStorageKey, JSON.stringify(tulioEncode()));
            } catch (error) {
                console.warn("Migração não persistida; base anterior preservada.", error);
            }
        }

        bindTulio(page);
        renderTulioChat();
        renderTulioEditor();
    } catch (error) {
        if (tulioElement("tulioPage") === page) {
            tulioElement("tulioStatus").textContent = "Não foi possível carregar o Túlio.";
        }
        console.error(error);
    }
}

/** Salva alterações locais e atualiza os dois ambientes. */
function saveTulio() {
    let message = "Conhecimento salvo neste navegador.";

    try {
        localStorage.setItem(tulioStorageKey, JSON.stringify(tulioEncode()));
    } catch (error) {
        message = "Alteração disponível nesta sessão; não foi possível persistir.";
        console.warn(error);
    }

    tulioPath = ["root"];
    tulioFeedback = null;
    tulioRetries = [];
    renderTulioChat();
    renderTulioEditor();
    tulioElement("tulioStatus").textContent = message;
}


// ==================================================
// 3. ATENDIMENTO EM CASCATA
// ==================================================

/** @param {string} text - Texto cadastrado, exibido sem interpretar HTML. */
function tulioBubble(text, user = false) {
    const bubble = document.createElement("div");
    bubble.className = user ? "tulioBubble tulioUser" : "tulioBubble";
    bubble.textContent = text;
    return bubble;
}

/** Cria uma opção de resposta predefinida dentro do chat. */
function tulioOption(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", action);
    return button;
}

/** Exibe uma etapa de conversa, preservando a ordem das mensagens. */
function tulioRenderPath(conversation, path, showGreeting = true) {
    path.forEach((id, index) => {
        if (index === 0 && !showGreeting) return;
        const node = tulioNode(id);
        if (index > 0) conversation.append(tulioBubble(node.title, true));
        conversation.append(tulioBubble(node.message));
    });
}

/** Reconstrói o histórico e apresenta as opções ou a avaliação da solução. */
function renderTulioChat() {
    const conversation = tulioElement("tulioConversation");
    conversation.replaceChildren();
    const options = document.createElement("div");
    options.className = "tulioOptions";

    // Tentativas anteriores continuam visíveis quando a solução não ajuda.
    for (const [index, path] of tulioRetries.entries()) {
        tulioRenderPath(conversation, path, index === 0);
        conversation.append(tulioBubble("Essa solução ajudou?"));
        conversation.append(tulioBubble("Não, ainda preciso de ajuda.", true));
        conversation.append(tulioBubble(tulioSupportHint));
    }

    tulioRenderPath(conversation, tulioPath, tulioRetries.length === 0);
    const current = tulioNode(tulioPath[tulioPath.length - 1]);
    const children = tulioChildren(current.id);

    for (const node of children) {
        options.append(tulioOption(node.title + "  ›", () => {
            tulioPath.push(node.id);
            tulioFeedback = null;
            renderTulioChat();
        }));
    }

    if (current.type === "answer") {
        conversation.append(tulioBubble("Essa solução ajudou?"));

        if (tulioFeedback === "yes") {
            conversation.append(tulioBubble("Sim, resolveu!", true));
            conversation.append(tulioBubble(tulioBot.messages.despedida));
        } else {
            options.append(tulioOption("Sim, resolveu!", () => {
                tulioFeedback = "yes";
                renderTulioChat();
            }));
            options.append(tulioOption("Não, ainda preciso de ajuda.", () => {
                tulioRetries.push([...tulioPath]);
                tulioPath = ["root"];
                tulioFeedback = null;
                renderTulioChat();
            }));
        }
    } else if (!children.length) {
        conversation.append(tulioBubble("Ainda não há orientações cadastradas nesta categoria."));
    }

    if (options.childElementCount) conversation.append(options);

    tulioElement("tulioBack").disabled = tulioPath.length === 1 || tulioFeedback === "yes";
    conversation.scrollTop = conversation.scrollHeight;
}


// ==================================================
// 4. EDITOR DA ÁRVORE
// ==================================================

/** @param {string} id - Nó cuja descendência deve ser identificada. */
function tulioDescendants(id) {
    const result = new Set();
    const pending = [id];

    while (pending.length) {
        const parent = pending.pop();
        for (const child of tulioChildren(parent)) {
            result.add(child.id);
            pending.push(child.id);
        }
    }

    return result;
}

/** Renderiza categorias e orientações em qualquer profundidade. */
function renderTulioEditor() {
    const tree = tulioElement("tulioTree");
    tree.replaceChildren();

    // Cada categoria contém um grupo de filhos ligados por conectores CSS.
    function createBranch(node) {
        const branch = document.createElement("li");
        const card = document.createElement("div");
        card.className = "tulioFlowCard";

        const button = document.createElement("button");
        button.type = "button";
        button.className = "tulioFlowNode";
        button.dataset.kind = node.type;
        button.setAttribute("aria-pressed", String(tulioEditing === node.id));

        const kind = document.createElement("small");
        kind.textContent = node.id === "root" ? "INÍCIO" :
            node.type === "category" ? "CATEGORIA" : "ORIENTAÇÃO";
        const title = document.createElement("strong");
        title.textContent = node.title;
        const preview = document.createElement("span");
        preview.textContent = node.message;
        button.append(kind, title, preview);

        button.addEventListener("click", () => {
            if (node.id === "root") {
                tulioEditing = null;
                tulioNewParent = "root";
            } else {
                tulioEditing = node.id;
            }
            renderTulioEditor();
        });

        card.append(button);

        if (node.type === "category") {
            const add = document.createElement("button");
            add.type = "button";
            add.className = "tulioFlowAdd";
            add.textContent = "+ Adicionar opção";
            add.addEventListener("click", () => {
                tulioEditing = null;
                tulioNewParent = node.id;
                renderTulioEditor();
                tulioElement("tulioTitle").focus();
            });
            card.append(add);
        }

        branch.append(card);
        const children = tulioChildren(node.id);

        if (children.length) {
            const group = document.createElement("ul");
            for (const child of children) group.append(createBranch(child));
            branch.append(group);
        }

        return branch;
    }

    const root = document.createElement("ul");
    root.className = "tulioFlowRoot";
    root.append(createBranch(tulioNode("root")));
    tree.append(root);

    const editing = tulioNode(tulioEditing);
    const excluded = editing ? tulioDescendants(editing.id) : new Set();
    const parentSelect = tulioElement("tulioParent");
    parentSelect.replaceChildren();

    for (const node of tulioNodes) {
        if (node.type !== "category" || node.id === tulioEditing || excluded.has(node.id)) continue;

        const option = document.createElement("option");
        option.value = node.id;

        const names = [node.title];
        let ancestor = tulioNode(node.parent);
        while (ancestor) {
            names.unshift(ancestor.title);
            ancestor = tulioNode(ancestor.parent);
        }

        option.textContent = names.join(" / ");
        parentSelect.append(option);
    }

    parentSelect.value = editing ? editing.parent : tulioNewParent;
    if (!parentSelect.value) parentSelect.value = "root";
    tulioElement("tulioType").value = editing ? editing.type : "category";
    tulioElement("tulioType").disabled = Boolean(editing && tulioChildren(editing.id).length);
    tulioElement("tulioTitle").value = editing ? editing.title : "";
    tulioElement("tulioMessage").value = editing ? editing.message : "";
    tulioElement("tulioFormTitle").textContent = editing ? "Editar conhecimento" : "Novo conhecimento";

    for (const id of ["tulioDelete", "tulioUp", "tulioDown"]) {
        tulioElement(id).hidden = !editing;
    }
}

/** @param {SubmitEvent} event - Envio do formulário de conhecimento. */
function submitTulio(event) {
    event.preventDefault();

    const node = {
        id: tulioEditing || ("node-" + Date.now() + "-" + Math.random().toString(36).slice(2)),
        parent: tulioElement("tulioParent").value,
        type: tulioElement("tulioType").value,
        title: tulioElement("tulioTitle").value.trim(),
        message: tulioElement("tulioMessage").value.trim()
    };

    const next = tulioEditing
        ? tulioNodes.map(item => item.id === tulioEditing ? node : item)
        : [...tulioNodes, node];

    if (!tulioValid(next)) {
        tulioElement("tulioStatus").textContent = "Verifique os campos e a estrutura da categoria.";
        return;
    }

    tulioNodes = next;
    tulioEditing = node.id;
    saveTulio();
}

/** Exclui uma orientação ou categoria e seus descendentes após confirmação. */
function deleteTulio() {
    if (!tulioEditing) return;
    const descendants = tulioDescendants(tulioEditing);

    if (!window.confirm("Excluir este conhecimento e seus " + descendants.size + " descendente(s)?")) return;

    descendants.add(tulioEditing);
    tulioNodes = tulioNodes.filter(node => !descendants.has(node.id));
    tulioEditing = null;
    saveTulio();
}

/** @param {number} direction - -1 para subir, 1 para descer entre irmãos. */
function moveTulio(direction) {
    const node = tulioNode(tulioEditing);
    if (!node) return;

    const siblings = tulioChildren(node.parent);
    const target = siblings[siblings.indexOf(node) + direction];
    if (!target) return;

    const a = tulioNodes.indexOf(node);
    const b = tulioNodes.indexOf(target);
    [tulioNodes[a], tulioNodes[b]] = [tulioNodes[b], tulioNodes[a]];
    saveTulio();
}

/** Exporta a base local para backup ou revisão pela equipe de TI. */
function exportTulio() {
    const blob = new Blob([JSON.stringify(tulioEncode(), null, 4)], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "tulio-knowledge.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}


// ==================================================
// 5. EVENTOS DA SEÇÃO
// ==================================================

/** @param {HTMLElement} page - Fragmento atual da seção de suporte. */
function bindTulio(page) {
    page.querySelectorAll("[data-tulio-tab]").forEach(button => {
        button.addEventListener("click", () => {
            const tab = button.dataset.tulioTab;
            page.querySelectorAll("[data-tulio-tab]").forEach(item => {
                item.setAttribute("aria-pressed", String(item.dataset.tulioTab === tab));
            });
            page.querySelectorAll("[data-tulio-panel]").forEach(panel => {
                panel.hidden = panel.dataset.tulioPanel !== tab;
            });
        });
    });

    tulioElement("tulioBack").addEventListener("click", () => {
        if (tulioPath.length > 1) tulioPath.pop();
        tulioFeedback = null;
        renderTulioChat();
    });

    tulioElement("tulioHome").addEventListener("click", () => {
        tulioPath = ["root"];
        tulioFeedback = null;
        tulioRetries = [];
        renderTulioChat();
    });

    tulioElement("tulioNew").addEventListener("click", () => {
        tulioEditing = null;
        tulioNewParent = "root";
        renderTulioEditor();
    });

    tulioElement("tulioForm").addEventListener("submit", submitTulio);
    tulioElement("tulioDelete").addEventListener("click", deleteTulio);
    tulioElement("tulioUp").addEventListener("click", () => moveTulio(-1));
    tulioElement("tulioDown").addEventListener("click", () => moveTulio(1));
    tulioElement("tulioExport").addEventListener("click", exportTulio);
}
