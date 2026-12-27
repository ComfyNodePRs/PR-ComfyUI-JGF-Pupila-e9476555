# SPDX-License-Identifier: GPL-3.0-or-later
"""A11: la lista blanca de importaciones por capa, con el módulo `ast`."""
import tempfile
import unittest
from pathlib import Path

import _repositorio as repo
import _ruta

RAIZ = _ruta.RAIZ
POR_NOMBRE = ("easydict", "albumentations", "albucore", "impact", "dlib", "onnx", "cv2",
              "PIL", "scipy", "skimage", "sklearn", "requests", "urllib3", "comfyui")
CAPAS = ("nucleo", "huellas", "adaptador", "comfyui", "entrada")


class A11_Lista_blanca_por_capa(unittest.TestCase):
    def test_la_biblioteca_estandar_vale_en_todas_las_capas(self):
        for capa in CAPAS:
            with self.subTest(capa):
                self.assertEqual(repo.problemas_de_capa("import json\nfrom decimal import Decimal\nimport os.path\n", capa), [])

    def test_lo_de_fuera_que_cada_capa_si_puede(self):
        permitido = {"nucleo": [], "huellas": [], "adaptador": ["numpy", "insightface", "onnxruntime"],
                     "comfyui": ["torch", "numpy", "folder_paths"], "entrada": []}
        for capa, nombres in permitido.items():
            for nombre in nombres:
                with self.subTest(f"{capa} {nombre}"):
                    self.assertEqual(repo.problemas_de_capa(f"def f():\n    import {nombre}\n", capa), [])
                    self.assertEqual(repo.problemas_de_capa(f"from {nombre}.sub import algo\n", capa), [])

    def test_lo_de_fuera_que_cada_capa_no_puede(self):
        prohibido = {"nucleo": ["numpy", "torch", "insightface", "onnxruntime", "folder_paths"],
                     "huellas": ["numpy", "torch", "insightface", "onnxruntime", "folder_paths"],
                     "adaptador": ["torch", "folder_paths"], "comfyui": ["insightface", "onnxruntime"],
                     "entrada": ["numpy", "torch", "insightface", "onnxruntime", "folder_paths"]}
        for capa, nombres in prohibido.items():
            for nombre in nombres:
                with self.subTest(f"{capa} {nombre}"):
                    r = repo.problemas_de_capa(f"import {nombre}\n", capa)
                    self.assertEqual(len(r), 1)
                    self.assertIn(nombre, r[0])

    def test_cada_nombre_de_la_lista_hace_fallar_en_todas_las_capas_y_de_cuatro_maneras(self):
        formas = ("import {n}", "import {n} as A", "from {n} import x", "import {n}.core", "from {n}.core import x",
                  'import importlib\nimportlib.import_module("{n}")', '__import__("{n}")', 'import importlib as il\nil.import_module("{n}")')
        for n in POR_NOMBRE:
            for forma in formas:
                for capa in CAPAS:
                    with self.subTest(f"{n} {capa} {forma[:22]!r}"):
                        r = repo.problemas_de_capa(forma.format(n=n), capa)
                        self.assertTrue(any(n in m for m in r), (n, capa, forma, r))

    def test_importar_albumentations_con_otro_nombre_tambien_falla(self):
        self.assertTrue(repo.problemas_de_capa("import albumentations as A\n", "adaptador"))

    def test_json_en_el_nucleo_pasa(self):
        self.assertEqual(repo.problemas_de_capa("import json\n", "nucleo"), [])

    def test_un_nombre_calculado_no_se_ve(self):
        self.assertEqual(repo.problemas_de_capa('n = "easy" + "dict"\n__import__(n)\n', "adaptador"), [])

    def test_los_import_internos_van_en_un_solo_sentido(self):
        internos = {
            "nucleo": {"permitidos": [], "prohibidos": ["adaptador", "huellas", "nodo"]},
            "huellas": {"permitidos": [], "prohibidos": ["adaptador", "nucleo", "nodo"]},
            "adaptador": {"permitidos": ["huellas"], "prohibidos": ["nucleo", "nodo"]},
            "comfyui": {"permitidos": ["adaptador", "nucleo"], "prohibidos": ["nodo_otro", "huellas_x"]},
        }
        for capa, d in internos.items():
            for nombre in d["permitidos"]:
                for fuente in (f"from . import {nombre}\n", f"from .{nombre} import algo\n", f"from pupila import {nombre}\n",
                               f"from pupila.{nombre} import algo\n"):
                    with self.subTest(f"{capa} puede {fuente.strip()}"):
                        self.assertEqual(repo.problemas_de_capa(fuente, capa), [])
            for nombre in d["prohibidos"]:
                for fuente in (f"from . import {nombre}\n", f"from .{nombre} import algo\n", f"from pupila import {nombre}\n",
                               f"import pupila.{nombre}\n"):
                    with self.subTest(f"{capa} no puede {fuente.strip()}"):
                        r = repo.problemas_de_capa(fuente, capa)
                        self.assertEqual(len(r), 1)
                        self.assertIn(nombre, r[0])

    def test_el_adaptador_no_importa_el_nucleo_con_ninguna_forma(self):
        for f in ("from . import nucleo", "from .nucleo import x", "from pupila.nucleo import x", "import pupila.nucleo",
                  "from . import huellas, nucleo", "from .. import nucleo"):
            with self.subTest(f):
                self.assertTrue(repo.problemas_de_capa(f + "\n", "adaptador"))

    def test_la_entrada_de_la_raiz_solo_puede_traer_el_nodo(self):
        self.assertEqual(repo.problemas_de_capa("from .src.pupila.nodo import NODE_CLASS_MAPPINGS\n", "entrada"), [])
        self.assertTrue(repo.problemas_de_capa("from .src.pupila.adaptador import x\n", "entrada"))
        self.assertTrue(repo.problemas_de_capa("from .src.pupila import nucleo\n", "entrada"))

    def test_un_fichero_que_no_se_puede_analizar_falla(self):
        self.assertTrue(repo.problemas_de_capa("import (\n", "nucleo"))

    def test_cada_py_del_paquete_tiene_una_capa(self):
        for ruta in sorted((RAIZ / "src" / "pupila").glob("*.py")):
            with self.subTest(ruta.name):
                self.assertIsNotNone(repo.capa_de(ruta.relative_to(RAIZ).as_posix()))

    def test_un_py_nuevo_sin_capa_falla_hasta_que_se_la_demos(self):
        self.assertIsNone(repo.capa_de("src/pupila/nuevo.py"))
        r = repo.problemas_de_las_capas(RAIZ, ["src/pupila/nuevo.py"])
        self.assertEqual(len(r), 1)
        self.assertIn("sin capa", r[0])

    def test_el_paquete_real_pasa(self):
        rutas = [r for r in repo.ficheros_del_zip(RAIZ) if r.endswith(".py") and not r.startswith("tests/")]
        self.assertIn("src/pupila/nodo.py", rutas)
        self.assertIn("__init__.py", rutas)
        self.assertEqual(repo.problemas_de_las_capas(RAIZ, rutas), [])

    def test_una_capa_mal_puesta_en_un_arbol_de_mentira_falla_con_el_fichero_y_la_linea(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            (raiz / "src" / "pupila").mkdir(parents=True)
            (raiz / "src" / "pupila" / "nucleo.py").write_text("import json\nimport numpy\n", encoding="utf-8")
            r = repo.problemas_de_las_capas(raiz, ["src/pupila/nucleo.py"])
        self.assertEqual(len(r), 1)
        self.assertTrue(r[0].startswith("src/pupila/nucleo.py:2:"))


if __name__ == "__main__":
    unittest.main()
