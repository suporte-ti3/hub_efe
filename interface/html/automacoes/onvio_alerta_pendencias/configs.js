/** Monitor somente leitura; nenhuma chamada à rotina nesta etapa. */
function initAlertMonitor(root) {
    root.querySelector("[data-alert-back]").onclick = () => openDepartment("Geral");
    const departments = ["Certidão Negativa de Débito","Contabilidade","Financeiro","Tributário","Legalização","Trabalhista","Comercial","Legalização Obsoleto","Obsoleto Patrimônio"];
    const body = root.querySelector("[data-alert-departments]");
    for (const department of departments) {
        const row = document.createElement("tr");
        for (const value of [department,"—","Sem dados","Sem dados"]) {
            const cell = document.createElement("td");
            cell.textContent = value;
            row.append(cell);
        }
        body.append(row);
    }
}
