/** Validação e edição da árvore de conhecimentos. */
let tulioEditing = null;
let tulioNewParent = "root";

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

function tulioUpsert(node) {
    const next = tulioEditing ? tulioNodes.map(item => item.id === tulioEditing ? node : item) : [...tulioNodes, node];
    if (!tulioValid(next)) return false;
    tulioNodes = next;
    tulioEditing = node.id;
    return true;
}

function tulioRemove() {
    const descendants = tulioDescendants(tulioEditing);
    descendants.add(tulioEditing);
    tulioNodes = tulioNodes.filter(node => !descendants.has(node.id));
    tulioEditing = null;
}

function tulioMove(direction) {
    const node = tulioNode(tulioEditing);
    if (!node) return;

    const siblings = tulioChildren(node.parent);
    const target = siblings[siblings.indexOf(node) + direction];
    if (!target) return;

    const a = tulioNodes.indexOf(node);
    const b = tulioNodes.indexOf(target);
    [tulioNodes[a], tulioNodes[b]] = [tulioNodes[b], tulioNodes[a]];
    return true;
}
