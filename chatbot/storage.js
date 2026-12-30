/** Persistência e conversão da base de conhecimento do Túlio. */
const tulioStorageKey = "hub-efe.tulio.v2";
const tulioLegacyKey = "hub-efe.tulio.v1";
const tulioDefaultBot = {
    "name": "Túlio, o TI",
    "messages": {
        "saudacao": "Olá, tudo bem? Em que posso te ajudar?",
        "despedida": "Foi um prazer atendê-lo, até a próxima. 😁🖐️"
    }
};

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

async function tulioLoadKnowledge() {
    if (hubDesktop) {
        const data = await hubRead("load_knowledge");
        return {nodes: tulioDecode(data), bot: data.bot, migrated: false};
    }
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
        const response = await fetch("../chatbot/knowledge.json");
        if (!response.ok) throw new Error("Falha ao carregar a base inicial.");
        const data = await response.json();
        nodes = tulioDecode(data);
        bot = data.bot;
    }
    return {nodes, bot, migrated};
}

async function tulioPersistKnowledge() {
    if (hubDesktop) return hubWrite("save_knowledge", tulioEncode());
    localStorage.setItem(tulioStorageKey, JSON.stringify(tulioEncode()));
}

function tulioExportData() {
    return JSON.stringify(tulioEncode(), null, 4);
}
