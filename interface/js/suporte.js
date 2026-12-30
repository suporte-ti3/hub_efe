/** Interface visual do atendimento e treinamento do Túlio. */

function tulioElement(id) {
    return document.getElementById(id);
}

async function initTulio() {
    const page = tulioElement("tulioPage");

    try {
        const {nodes, bot, migrated} = await tulioLoadKnowledge();

        // Evita atualizar uma seção que já foi substituída pela navegação.
        if (tulioElement("tulioPage") !== page) return;

        tulioNodes = nodes;
        tulioBot = bot;
        tulioResetConversation();
        tulioNewParent = "root";
        tulioEditing = null;
        page.querySelector(".tulioHeader h2").textContent = tulioBot.name;

        if (migrated) {
            try {
                await tulioPersistKnowledge();
            } catch (error) {
                console.warn("Migração não persistida; base anterior preservada.", error);
            }
        }

        bindTulio(page);
        renderTulioChat();
        if (hubCanTrain()) renderTulioEditor();
    } catch (error) {
        if (tulioElement("tulioPage") === page) {
            tulioElement("tulioStatus").textContent = "Não foi possível carregar o Túlio.";
        }
        console.error(error);
    }
}

async function saveTulio() {
    const page = tulioElement("tulioPage");
    let message = hubDesktop ? "Conhecimento salvo em chatbot/knowledge.json." : "Conhecimento salvo neste navegador.";
    tulioResetConversation();
    renderTulioChat();
    renderTulioEditor();
    tulioElement("tulioStatus").textContent = "Salvando...";

    try {
        await tulioPersistKnowledge();
    } catch (error) {
        message = "Alteração disponível nesta sessão; não foi possível persistir.";
        console.warn(error);
    }

    if (tulioElement("tulioPage") === page) tulioElement("tulioStatus").textContent = message;
}

function tulioBubble(text, user = false) {
    const bubble = document.createElement("div");
    bubble.className = user ? "tulioBubble tulioUser" : "tulioBubble";
    bubble.textContent = text;
    return bubble;
}

function tulioOption(label, action) {
    const button = document.createElement("button");
    button.type = "button";
    button.textContent = label;
    button.addEventListener("click", action);
    return button;
}

function tulioRenderPath(conversation, path, showGreeting = true) {
    path.forEach((id, index) => {
        if (index === 0 && !showGreeting) return;
        const node = tulioNode(id);
        if (index > 0) conversation.append(tulioBubble(node.title, true));
        conversation.append(tulioBubble(node.message));
    });
}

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
            tulioSelect(node.id);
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
                tulioAccept();
                renderTulioChat();
            }));
            options.append(tulioOption("Não, ainda preciso de ajuda.", () => {
                tulioRetry();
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

function submitTulio(event) {
    event.preventDefault();

    const node = {
        id: tulioEditing || ("node-" + Date.now() + "-" + Math.random().toString(36).slice(2)),
        parent: tulioElement("tulioParent").value,
        type: tulioElement("tulioType").value,
        title: tulioElement("tulioTitle").value.trim(),
        message: tulioElement("tulioMessage").value.trim()
    };

    if (!tulioUpsert(node)) {
        tulioElement("tulioStatus").textContent = "Verifique os campos e a estrutura da categoria.";
        return;
    }
    saveTulio();
}

function deleteTulio() {
    if (!tulioEditing) return;
    const descendants = tulioDescendants(tulioEditing);

    if (!window.confirm("Excluir este conhecimento e seus " + descendants.size + " descendente(s)?")) return;

    tulioRemove();
    saveTulio();
}

function moveTulio(direction) {
    if (tulioMove(direction)) saveTulio();
}

function exportTulio() {
    const blob = new Blob([tulioExportData()], { type: "application/json" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = "tulio-knowledge.json";
    link.click();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
}

/** Zoom restrito à árvore, preservando a posição sob o cursor. */
function bindTulioZoom() {
    const tree = tulioElement("tulioTree");
    const reset = tulioElement("tulioZoomReset");
    let zoom = 1;
    function change(next, x = tree.clientWidth / 2, y = tree.clientHeight / 2) {
        const previous = zoom;
        zoom = Math.max(.25, Math.min(2, Math.round(next * 100) / 100));
        const root = tree.querySelector(".tulioFlowRoot");
        const before = root?.getBoundingClientRect();
        const bounds = tree.getBoundingClientRect();
        const px = bounds.left + x, py = bounds.top + y;
        tree.style.setProperty("--tulio-zoom", zoom);
        if (root && before) {
            const after = root.getBoundingClientRect();
            tree.scrollLeft += after.left + (px - before.left) * zoom / previous - px;
            tree.scrollTop += after.top + (py - before.top) * zoom / previous - py;
        }
        reset.textContent = Math.round(zoom * 100) + "%";
        tulioElement("tulioZoomOut").disabled = zoom <= .25;
        tulioElement("tulioZoomIn").disabled = zoom >= 2;
    }
    tulioElement("tulioZoomOut").addEventListener("click", () => change(zoom - .1));
    tulioElement("tulioZoomIn").addEventListener("click", () => change(zoom + .1));
    reset.addEventListener("click", () => change(1));
    tree.addEventListener("wheel", event => {
        if (!event.ctrlKey) return;
        event.preventDefault();
        const rect = tree.getBoundingClientRect();
        change(zoom + (event.deltaY < 0 ? .1 : -.1), event.clientX - rect.left, event.clientY - rect.top);
    }, {passive: false});
}

function bindTulio(page) {
    if (!hubCanTrain()) {
        page.querySelector('[data-tulio-tab="editor"]')?.remove();
        page.querySelector('[data-tulio-panel="editor"]')?.remove();
        tulioElement("tulioBack").addEventListener("click", () => { tulioBack(); renderTulioChat(); });
        tulioElement("tulioHome").addEventListener("click", () => { tulioResetConversation(); renderTulioChat(); });
        return;
    }
    bindTulioZoom();
    page.querySelectorAll("[data-tulio-tab]").forEach(button => {
        button.addEventListener("click", () => {
            const tab = button.dataset.tulioTab;
            page.dataset.mode = tab;
            page.querySelectorAll("[data-tulio-tab]").forEach(item => {
                item.setAttribute("aria-pressed", String(item.dataset.tulioTab === tab));
            });
            page.querySelectorAll("[data-tulio-panel]").forEach(panel => {
                panel.hidden = panel.dataset.tulioPanel !== tab;
            });
        });
    });

    tulioElement("tulioBack").addEventListener("click", () => {
        tulioBack();
        renderTulioChat();
    });

    tulioElement("tulioHome").addEventListener("click", () => {
        tulioResetConversation();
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