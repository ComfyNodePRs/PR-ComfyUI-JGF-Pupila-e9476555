# SPDX-License-Identifier: GPL-3.0-or-later
"""La puerta de publicar: sale con 1 y dice qué falta si el repositorio todavía no está listo para el registro.

Uso, desde la raíz del repositorio:    python3 tests/exigir_publicable.py
(con otra raíz:                        python3 tests/exigir_publicable.py <carpeta>)
El flujo de publicación lo corre antes de enviar nada. A6 y A14 dejan pasar los campos vacíos y el commit de relleno
mientras faltan datos; esta puerta no.
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _repositorio as repo


def main(argumentos):
    raiz = Path(argumentos[0]) if argumentos else Path(__file__).resolve().parent.parent
    problemas = repo.problemas_para_publicar(raiz)
    if problemas:
        print("Todavía no se puede publicar:")
        for problema in problemas:
            print(f"  - {problema}")
        return 1
    print("Listo para publicar.")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
