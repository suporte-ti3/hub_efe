// 1. Integração desktop do Hub EFE

/**
 * Encaminha o acesso ao suporte para o Windows quando executado no desktop.
 * No navegador, preserva o comportamento normal do link.
 */
document.addEventListener("click", async (event) => {
    const link = event.target.closest("a[data-hub-support]");
    if (!link || !window.pywebview?.api?.open_support) return;

    event.preventDefault();
    try {
        const result = await window.pywebview.api.open_support();
        if (!result.success) throw new Error(result.message);
    } catch (error) {
        alert("Não foi possível abrir o suporte no Teams. " + error.message);
    }
});

// 2. Persistência desktop; aguarda a inicialização da API nativa.
const hubDesktop = new URLSearchParams(location.search).get("desktop") === "1";
const hubNativeReady = hubDesktop ? new Promise((resolve, reject) => {
    if (window.pywebview?.api) { resolve(window.pywebview.api); return; }
    const timer = setTimeout(() => reject(new Error("API desktop indisponível.")), 10000);
    window.addEventListener("pywebviewready", () => {
        clearTimeout(timer);
        resolve(window.pywebview.api);
    }, {once: true});
}) : Promise.resolve(null);

let hubWriteQueue = Promise.resolve();

async function hubRead(method) {
    await hubWriteQueue;
    const api = await hubNativeReady;
    const result = await api[method]();
    if (!result.success) throw new Error(result.message);
    return result.data;
}

function hubWrite(method, data) {
    const snapshot = JSON.parse(JSON.stringify(data));
    const pending = hubWriteQueue.then(async () => {
        const api = await hubNativeReady;
        const result = await api[method](snapshot);
        if (!result.success) throw new Error(result.message);
    });
    hubWriteQueue = pending.catch(() => {});
    return pending;
}
