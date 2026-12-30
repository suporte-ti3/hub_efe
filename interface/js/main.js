/** HUB EFE — main.js: inicialização e eventos globais da interface. */

// ==================================================
// 1. INICIALIZAÇÃO
// ==================================================

document.addEventListener("DOMContentLoaded", async () => {
    if (!await authenticateHub()) return;
    bindHubSession();
    await restoreDesktopPreferences();
    const content = document.getElementById("sectionContent");

    // Menu principal.
    document.querySelectorAll("[data-section]").forEach(button => {
        button.addEventListener("click", () => navigateTo(button.dataset.section));
    });

    // Eventos delegados: continuam funcionando após trocar o fragmento HTML.
    content.addEventListener("click", event => {
        const department = event.target.closest("[data-department]");

        if (department) {
            openDepartment(department.dataset.department);
        }

        handleSettingsClick(event);
    });

    content.addEventListener("change", handleSettingsChange);

    navigateTo(preferences.startSection);
});
