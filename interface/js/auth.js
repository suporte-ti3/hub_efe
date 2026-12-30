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
    return new Promise(resolve => {
        button.addEventListener("click", async () => {
            button.disabled = true;
            status.textContent = "Conclua o login no navegador Microsoft.";
            try {
                const api = await hubNativeReady;
                const result = await api.login();
                if (!result.success) throw new Error(result.message);
                hubIdentity = result.data;
                const labels = {AdminMaster: "Admin Master", Admin: "Admin", User: "Comum"};
                document.getElementById("authIdentity").textContent =
                    hubIdentity.name + " · " + labels[hubIdentity.role];
                screen.hidden = true;
                document.body.classList.remove("auth-locked");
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
    document.body.classList.add("auth-locked");
    document.getElementById("authScreen").hidden = false;
    document.getElementById("authLogin").disabled = true;
    try {
        await hubWriteQueue;
        const api = await hubNativeReady;
        await api.logout();
        location.reload();
    } catch (error) {
        document.getElementById("authStatus").textContent = "Feche e reabra o Hub para encerrar a sessão.";
    }
}

function bindHubSession() {
    document.getElementById("authLogout").addEventListener("click", endHubSession);
    setInterval(async () => {
        try {
            const api = await hubNativeReady;
            const result = await api.session_status();
            if (!result.success || !result.data) location.reload();
        } catch (error) {
            document.body.classList.add("auth-locked");
            document.getElementById("authScreen").hidden = false;
            document.getElementById("authStatus").textContent = "Sessão indisponível. Reinicie o Hub.";
        }
    }, 30000);
}
