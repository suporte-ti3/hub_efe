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
