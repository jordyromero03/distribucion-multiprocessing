import signal


def arrancar(coordinador) -> None:
    """iniciar() para la GUI y la terminal: los procesos creados aquí heredan «ignorar Ctrl+C»."""
    anterior = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        coordinador.iniciar()
    finally:
        signal.signal(signal.SIGINT, anterior)  # Ctrl+C lo atiende solo el principal
