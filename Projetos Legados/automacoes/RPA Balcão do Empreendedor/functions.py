from threading import Thread, Event
from time import monotonic
from math import ceil


def await_with_countdown(func, *args, timeout=30, **kwargs):
    stop_event = Event()

    def countdown():
        inicio = monotonic()

        while not stop_event.is_set():
            restante = max(0, ceil(timeout - (monotonic() - inicio)))

            print(
                f"\rAguardando elemento... {restante}s",
                end="",
                flush=True
            )

            if restante == 0:
                break

            stop_event.wait(0.2)

    thread = Thread(target=countdown, daemon=True)
    thread.start()

    try:
        return func(*args, **kwargs)

    finally:
        stop_event.set()
        thread.join()
        print("\r" + " " * 50 + "\r", end="", flush=True)