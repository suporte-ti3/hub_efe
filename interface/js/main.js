// Inicialização da interface, independente do Python.
document.addEventListener("DOMContentLoaded", () => {
    document.querySelectorAll("[data-section]").forEach(button => {
        button.addEventListener("click", () => navigateTo(button.dataset.section));
    });

    document.getElementById("sectionContent").addEventListener("click", event => {
        const department = event.target.closest("[data-department]");
        if (department) openDepartment(department.dataset.department);
    });

    navigateTo("catalogo");
});
