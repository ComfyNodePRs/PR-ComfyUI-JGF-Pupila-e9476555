# SPDX-License-Identifier: GPL-3.0-or-later
"""A10: el núcleo solo conoce la biblioteca estándar.

Se corre desde la raíz del repositorio:
    python3 -m unittest discover -s tests -v
"""
import unittest

import _repositorio as repo
import _ruta  # pone src/ y tests/ en la ruta de importación

NUCLEO = _ruta.RAIZ / "src" / "pupila" / "nucleo.py"


class A10_El_nucleo(unittest.TestCase):
    def test_el_nucleo_real_pasa(self):
        self.assertTrue(NUCLEO.is_file(), "falta src/pupila/nucleo.py")
        self.assertEqual(repo.problemas_del_nucleo(NUCLEO.read_text(encoding="utf-8")), [])

    def test_solo_biblioteca_estandar_pasa(self):
        self.assertEqual(repo.problemas_del_nucleo("import math\nimport json\nfrom math import floor\n"), [])

    def test_un_import_numpy_falla(self):
        self.assertTrue(repo.problemas_del_nucleo("import numpy\n"))
        self.assertTrue(repo.problemas_del_nucleo("import numpy as np\n"))
        self.assertTrue(repo.problemas_del_nucleo("from numpy import array\n"))

    def test_torch_y_otros_de_fuera_fallan(self):
        for fuente in ("import torch\n", "import insightface.app\n", "import easydict\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_del_nucleo(fuente))

    def test_un_import_dentro_de_una_funcion_tambien_se_mira(self):
        self.assertTrue(repo.problemas_del_nucleo("def f():\n    import numpy\n"))

    def test_importar_algo_del_propio_paquete_falla(self):
        self.assertTrue(repo.problemas_del_nucleo("import pupila\n"))
        self.assertTrue(repo.problemas_del_nucleo("from pupila import adaptador\n"))
        self.assertTrue(repo.problemas_del_nucleo("from . import adaptador\n"))
        self.assertTrue(repo.problemas_del_nucleo("from .adaptador import x\n"))

    def test_las_palabras_prohibidas_fallan_donde_esten(self):
        for texto in ("# buffalo\n", "X = 'insightface'\n", '"""Usa ONNX."""\n', "# onnxruntime\n", "# BUFFALO_L\n"):
            with self.subTest(texto=texto):
                self.assertTrue(repo.problemas_del_nucleo("import math\n" + texto))

    def test_el_mensaje_dice_que_falla(self):
        mensaje = repo.problemas_del_nucleo("import numpy\n")[0]
        self.assertIn("numpy", mensaje)


if __name__ == "__main__":
    unittest.main()
