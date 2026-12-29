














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

    if (!tulioUpsert(node)) {
        tulioElement("tulioStatus").textContent = "Verifique os campos e a estrutura da categoria.";
        return;
    }
    saveTulio();
}

/** Exclui uma orientação ou categoria e seus descendentes após confirmação. */
function deleteTulio() {
    if (!tulioEditing) return;
    const descendants = tulioDescendants(tulioEditing);

    if (!window.confirm("Excluir este conhecimento e seus " + descendants.size + " descendente(s)?")) return;

    tulioRemove();
    saveTulio();
}

/** @param {number} direction - -1 para subir, 1 para descer entre irmãos. */
function moveTulio(direction) {
    if (tulioMove(direction)) saveTulio();
}

/** Exporta a base local para backup ou revisão pela equipe de TI. */
function exportTulio() {
    const blob = new Blob([tulioExportData()], { type: "application/json" });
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
