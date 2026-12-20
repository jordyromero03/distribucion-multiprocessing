import signal


def arrancar(coordinador) -> None:
    """iniciar() para la GUI y la terminal, con dos cuidados que dependen del sistema operativo."""
    # los procesos creados aquí heredan «ignorar Ctrl+C»: lo atiende solo el principal
    anterior = signal.signal(signal.SIGINT, signal.SIG_IGN)
    try:
        coordinador.iniciar()
    except OSError:
        # cerrar() hace join() de todos y falla con los que no arrancaron: las colas quedarían
        # abiertas y el programa no terminaría al salir
        coordinador._procesos = [p for p in coordinador._procesos if p.pid is not None]
        raise
    finally:
        signal.signal(signal.SIGINT, anterior)
