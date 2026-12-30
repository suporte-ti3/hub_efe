
import threading

from rules import FileOrganizer


def execute_separation(app, parameters):
    """Executa a estratégia de separação."""

    try:
        organizer = FileOrganizer(
            directory=parameters["directory"],
            folder_name=parameters["folder_name"],
            progress_callback=app.update_progress
        )

        rule = parameters["rule"]

        if rule == "quantity":
            result = organizer.by_quantity(
                quantity=parameters["quantity"]
            )

        elif rule == "size":
            result = organizer.by_size(
                max_size=parameters["size"],
                unit=parameters["unit"]
            )

        elif rule == "date":
            result = organizer.by_date(
                period=parameters["period"]
            )

        elif rule == "extension":
            result = organizer.by_extension()

        elif rule == "alphabetical":
            result = organizer.by_alphabetical()

        else:
            raise ValueError(
                f"Estratégia desconhecida: {rule}"
            )

        app.finish_separation(result)

    except Exception as error:
        app.show_error(error)


def start_separation(app, parameters):
    """Inicia o processamento em segundo plano."""

    thread = threading.Thread(
        target=execute_separation,
        args=(app, parameters),
        daemon=True
    )

    thread.start()
