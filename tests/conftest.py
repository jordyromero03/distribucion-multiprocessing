from pathlib import Path

import pytest

RAIZ = Path(__file__).resolve().parent.parent


@pytest.fixture(scope="session")
def ruta_caso() -> str:
    return str(RAIZ / "datos" / "caso_distribucion.json")
