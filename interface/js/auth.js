/** Autenticação desktop; nenhuma credencial é recebida pela interface. */
let hubIdentity = null;

/** Verifica se o usuário pode administrar conhecimentos. */
function hubCanTrain() {
    return ["AdminMaster", "Admin"].includes(hubIdentity?.role);
}

/** Aguarda autenticação antes de inicializar a aplicação. */
async function authenticateHub() {
    const screen = document.getElementById("authScreen");
    const button = document.getElementById("authLogin");
    const status = document.getElementById("authStatus");
    if (!hubDesktop) {
        button.disabled = true;
        status.textContent = "Abra o Hub pelo main.py para autenticar.";
        return false;
    }
    function unlock(identity) {
        hubIdentity = identity;
        document.getElementById("authIdentity").textContent = identity.name;
        document.getElementById("authMenuName").textContent = identity.name;
        document.getElementById("authProfileEmail").textContent = identity.email || "E-mail indisponível";
        document.getElementById("authInitials").textContent = identity.name.trim().split(/\s+/).slice(0, 2).map(word => word[0] || "").join("").toUpperCase();
        const photo = document.getElementById("authPhoto");
        photo.hidden = true;
        // A foto é opcional: não atrasa nem impede a entrada no Hub.
        hubNativeReady.then(api => api.profile_photo()).then(result => {
            if (!result.success || !result.data || hubIdentity?.id !== identity.id ||
                document.body.classList.contains("auth-locked")) return;
            photo.onload = () => { photo.hidden = false; };
            photo.onerror = () => { photo.hidden = true; };
            photo.src = result.data;
        }).catch(() => {});
        screen.hidden = true;
        document.body.classList.remove("auth-locked");
    }

    button.disabled = true;
    status.textContent = "Verificando sessão Microsoft...";
    try {
        const api = await hubNativeReady;
        const result = await api.restore_session();
        if (result.success) {
            unlock(result.data);
            return true;
        }
        status.textContent = result.message;
    } catch (error) {
        status.textContent = "Não foi possível restaurar a sessão.";
    }
    button.disabled = false;

    return new Promise(resolve => {
        button.addEventListener("click", async () => {
            button.disabled = true;
            status.textContent = "Conclua o login no navegador Microsoft.";
            try {
                const api = await hubNativeReady;
                const result = await api.login();
                if (!result.success) throw new Error(result.message);
                unlock(result.data);
                resolve(true);
            } catch (error) {
                status.textContent = error.message;
                button.disabled = false;
            }
        });
    });
}

/** Encerra a sessão local e limpa o estado da interface. */
async function endHubSession() {
    if (onvioBusy || dasBusy || xmlBusy) { alert('Aguarde a operação terminar.'); return; }
    document.body.classList.add("auth-locked");
    document.getElementById("authScreen").hidden = false;
    document.getElementById("authLogin").disabled = true;
    try {
        await hubWriteQueue;
        const api = await hubNativeReady;
        const result = await api.logout();
        if (!result.success) throw new Error(result.message);
        location.reload();
    } catch (error) {
        document.getElementById("authStatus").textContent = error.message;
        const button = document.getElementById("authLogin");
        button.textContent = "Tentar sair novamente";
        button.disabled = false;
        button.onclick = endHubSession;
    }
}

function bindHubSession() {
    // Menu de perfil: abertura, fechamento e ações de navegação.
    const toggle = document.getElementById("authProfileToggle");
    const menu = document.getElementById("authProfileMenu");
    const profile = document.getElementById("authMyProfile");
    const details = document.getElementById("authProfileDetails");
    function setOpen(open) {
        menu.hidden = !open;
        toggle.setAttribute("aria-expanded", String(open));
        if (!open) {
            details.hidden = true;
            profile.setAttribute("aria-expanded", "false");
        }
    }
    toggle.addEventListener("click", () => setOpen(menu.hidden));
    document.addEventListener("click", event => {
        if (!event.target.closest(".authProfile")) setOpen(false);
    });
    document.addEventListener("keydown", event => {
        if (event.key === "Escape" && !menu.hidden) {
            setOpen(false);
            toggle.focus();
        }
    });
    profile.addEventListener("click", () => {
        details.hidden = !details.hidden;
        profile.setAttribute("aria-expanded", String(!details.hidden));
    });
    document.getElementById("authSettings").addEventListener("click", () => {
        setOpen(false);
        navigateTo("configuracoes");
    });
    document.getElementById("authLogout").addEventListener("click", () => {
        setOpen(false);
        endHubSession();
    });
    let checking = false;
    setInterval(async () => {
        if (checking || document.body.classList.contains("auth-locked")) return;
        checking = true;
        try {
            const api = await hubNativeReady;
            const result = await api.session_status();
            if (!result.success || !result.data || result.data.role !== hubIdentity.role || result.data.id !== hubIdentity.id) location.reload();
        } catch (error) {
            document.body.classList.add("auth-locked");
            document.getElementById("authScreen").hidden = false;
            document.getElementById("authStatus").textContent = "Sessão indisponível. Reinicie o Hub.";
        } finally {
            checking = false;
        }
    }, 30000);
}
