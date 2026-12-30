/**
 * HUB EFE — settings.js
 * Preferências visuais e navegação interna das configurações.
 * Nenhum segredo deve ser armazenado no localStorage.
 */

// ==================================================
// 1. PADRÕES E VALIDAÇÃO
// ==================================================

const preferenceDefaults = Object.freeze({
    theme: "gravitec",
    startSection: "catalogo",
    sidebar: "expanded",
    density: "comfortable"
});

const preferenceOptions = {
    theme: ["gravitec", "solucoes", "presente", "contabilidade", "bpo"],
    startSection: ["catalogo"],
    sidebar: ["expanded", "compact"],
    density: ["comfortable"]
};

const preferenceStorageKey = "hub-efe.preferences.v1";
let preferences = { ...preferenceDefaults };
let preferencesPersisted = true;


// ==================================================
// 2. ARMAZENAMENTO E APLICAÇÃO
// ==================================================

/** Recupera somente valores reconhecidos e aplica as preferências globais. */
function loadPreferences() {
    try {
        const saved = JSON.parse(localStorage.getItem(preferenceStorageKey) || "{}") || {};

        for (const key of Object.keys(preferenceDefaults)) {
            if (preferenceOptions[key].includes(saved[key])) {
                preferences[key] = saved[key];
            }
        }
    } catch (error) {
        preferencesPersisted = false;
        console.warn("Preferências locais indisponíveis.", error);
    }

    applyPreferences();
}

/** Aplica atributos no documento, inclusive fora da seção de configurações. */
function applyPreferences() {
    const root = document.documentElement;

    root.dataset.theme = preferences.theme;
    root.dataset.sidebar = preferences.sidebar;
    root.dataset.density = preferences.density;
}

/** Persiste apenas preferências não sensíveis; mantém a sessão se falhar. */
async function savePreferences() {
    applyPreferences();
    syncSettingsControls();
    try {
        if (hubDesktop) await hubWrite("save_preferences", preferences);
        else localStorage.setItem(preferenceStorageKey, JSON.stringify(preferences));
        preferencesPersisted = true;
    } catch (error) {
        preferencesPersisted = false;
        console.warn("Não foi possível salvar preferências.", error);
    }

    applyPreferences();
    syncSettingsControls();

    const status = document.querySelector("[data-settings-status]");

    if (status) {
        status.textContent = preferencesPersisted
            ? "Preferências salvas."
            : "Alteração aplicada nesta sessão. Armazenamento local indisponível.";
    }
}


// ==================================================
// 3. CONTROLES DA INTERFACE
// ==================================================

/** Sincroniza os controles após carregar o fragmento HTML das configurações. */
function syncSettingsControls() {
    const user = document.querySelector("[data-system-user]");
    const role = document.querySelector("[data-system-role]");
    const labels = {AdminMaster: "Admin Master", Admin: "Admin", User: "Comum"};
    if (user) user.textContent = hubIdentity?.name || "Indisponível";
    if (role) role.textContent = labels[hubIdentity?.role] || "Indisponível";

    document.querySelectorAll("[data-preference]").forEach(control => {
        control.value = preferences[control.dataset.preference];
    });

    document.querySelectorAll("[data-theme-choice]").forEach(button => {
        const selected = button.dataset.themeChoice === preferences.theme;

        button.setAttribute("aria-pressed", String(selected));
        button.querySelector(".themeState").textContent = selected ? "Em uso" : "Selecionar";
    });
}

/** @param {string} id - Identificador da categoria a exibir. */
function openSettingsTab(id) {
    document.querySelectorAll("[data-settings-panel]").forEach(panel => {
        panel.hidden = panel.dataset.settingsPanel !== id;
    });

    document.querySelectorAll("[data-settings-tab]").forEach(button => {
        button.setAttribute("aria-pressed", String(button.dataset.settingsTab === id));
    });
}

/** @param {MouseEvent} event - Clique delegado no painel central. */
function handleSettingsClick(event) {
    const tab = event.target.closest("[data-settings-tab]");
    const theme = event.target.closest("[data-theme-choice]");
    const reset = event.target.closest("[data-reset-preferences]");

    if (tab) {
        openSettingsTab(tab.dataset.settingsTab);
    } else if (theme && preferenceOptions.theme.includes(theme.dataset.themeChoice)) {
        preferences.theme = theme.dataset.themeChoice;
        savePreferences();
    } else if (reset && window.confirm("Restaurar as preferências pessoais do Hub?")) {
        preferences = { ...preferenceDefaults };
        savePreferences();
    }
}

/** @param {Event} event - Alteração de uma preferência pessoal. */
function handleSettingsChange(event) {
    const key = event.target.dataset.preference;

    if (Object.hasOwn(preferenceOptions, key) && preferenceOptions[key].includes(event.target.value)) {
        preferences[key] = event.target.value;
        savePreferences();
    }
}


// Restaura o tema antes da montagem do corpo da página.
loadPreferences();

/** Restaura as preferências do disco antes de iniciar a navegação desktop. */
async function restoreDesktopPreferences() {
    if (!hubDesktop) return;
    try {
        const saved = await hubRead("load_preferences");
        preferences = {...preferenceDefaults};
        for (const key of Object.keys(preferenceDefaults)) {
            if (preferenceOptions[key].includes(saved[key])) preferences[key] = saved[key];
        }
        applyPreferences();
    } catch (error) {
        preferencesPersisted = false;
        console.error(error);
        alert("Não foi possível restaurar as preferências: " + error.message);
    }
}
