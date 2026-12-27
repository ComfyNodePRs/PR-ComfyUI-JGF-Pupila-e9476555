# SPDX-License-Identifier: GPL-3.0-or-later
"""A9, A12, A13, A20 e I4: lo que el código del paquete no hace. Miran `src/pupila/*.py` con `ast`."""
import unittest

import _repositorio as repo
import _ruta

PAQUETE = sorted((_ruta.RAIZ / "src" / "pupila").glob("*.py"))


def del_paquete(comprobar):
    """Los motivos de todos los ficheros del paquete juntos, con su nombre."""
    return [f"{ruta.name}: {motivo}" for ruta in PAQUETE for motivo in comprobar(ruta.read_text(encoding="utf-8"))]


class A9_Sin_red_ni_descargas(unittest.TestCase):
    def test_el_paquete_real_pasa(self):
        self.assertGreaterEqual(len(PAQUETE), 3)
        self.assertEqual(del_paquete(repo.problemas_de_red), [])

    def test_cada_import_prohibido_falla(self):
        for fuente in ("import socket\n", "import urllib.request\n", "from urllib import parse\n", "import http.client\n",
                       "from http import client\n", "import requests\n", "def f():\n    import socket\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_de_red(fuente))

    def test_una_llamada_a_download_falla(self):
        for fuente in ("download(url)\n", "x.download(url)\n", "from a import b\nb.descargar.download_file(u)\n",
                       "get_model(ruta, download=True)\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_de_red(fuente))

    def test_lo_que_no_es_red_pasa(self):
        self.assertEqual(repo.problemas_de_red("import os\nimport hashlib\nx = 'Pupila no descarga modelos'\n"), [])


class A12_Llamadas_prohibidas(unittest.TestCase):
    def test_el_paquete_real_pasa(self):
        self.assertEqual(del_paquete(repo.problemas_de_llamadas_prohibidas), [])

    def test_cada_llamada_prohibida_falla(self):
        for fuente in ("torch.load(f)\n", "torch.jit.load(f)\n", "torch.jit.script(m)\n", "torch.hub.load(a, b)\n",
                       "torch.hub.download_url_to_file(u, d)\n", "numpy.load(f)\n", "np.load(f)\n", "FaceAnalysis(name='x')\n",
                       "insightface.app.FaceAnalysis(name='x')\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_de_llamadas_prohibidas(fuente))

    def test_nombrarlas_sin_llamarlas_no_falla(self):
        self.assertEqual(repo.problemas_de_llamadas_prohibidas("x = 'FaceAnalysis( torch.load numpy.load'\n# torch.load(f)\n"), [])


class A13_Los_paquetes_pesados_solo_dentro_de_funciones(unittest.TestCase):
    def test_el_paquete_real_pasa(self):
        self.assertEqual(del_paquete(repo.problemas_de_importacion_en_el_modulo), [])

    def test_arriba_del_todo_falla(self):
        for fuente in ("import insightface\n", "import onnxruntime as ort\n", "from insightface import model_zoo\n",
                       "import insightface.app\n", "try:\n    import onnxruntime\nexcept ImportError:\n    pass\n",
                       "if True:\n    import insightface\n", "class A:\n    import onnxruntime\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_de_importacion_en_el_modulo(fuente))

    def test_dentro_de_una_funcion_pasa(self):
        self.assertEqual(repo.problemas_de_importacion_en_el_modulo(
            "def cargar():\n    import insightface\n    try:\n        import onnxruntime\n    except ImportError:\n        pass\n"), [])

    def test_los_otros_imports_de_arriba_no_son_asunto_de_esta_prueba(self):
        self.assertEqual(repo.problemas_de_importacion_en_el_modulo("import os\nfrom . import huellas\n"), [])


class A20_El_paquete_no_escribe_ficheros(unittest.TestCase):
    def test_el_paquete_real_pasa(self):
        self.assertEqual(del_paquete(repo.problemas_de_escritura), [])

    def test_cada_forma_de_escribir_falla(self):
        for fuente in ("open(r, 'w')\n", "open(r, 'a')\n", "open(r, 'x')\n", "open(r, 'r+')\n", "open(r, 'wb')\n",
                       "open(r, mode='w')\n", "open(r, modo)\n", "p.write_text('x')\n", "p.write_bytes(b'x')\n",
                       "os.remove(r)\n", "os.rename(a, b)\n", "os.replace(a, b)\n", "shutil.copy(a, b)\n", "shutil.rmtree(a)\n",
                       "p.open('w')\n"):
            with self.subTest(fuente=fuente):
                self.assertTrue(repo.problemas_de_escritura(fuente))

    def test_leer_pasa(self):
        for fuente in ("open(r)\n", "open(r, 'r')\n", "open(r, 'rb')\n", "open(r, mode='rb')\n", "with open(r, 'rb') as f:\n    f.read()\n"):
            with self.subTest(fuente=fuente):
                self.assertEqual(repo.problemas_de_escritura(fuente), [])

    def test_los_ficheros_de_tests_quedan_fuera(self):
        self.assertTrue(all("tests" not in ruta.parts[-3:-1] for ruta in PAQUETE))


RAIZ = _ruta.RAIZ


class I4_Un_except_ancho_lleva_su_razon(unittest.TestCase):
    def test_el_paquete_entero_cumple(self):
        for ruta in sorted((RAIZ / "src").rglob("*.py")):
            with self.subTest(fichero=ruta.name):
                self.assertEqual(repo.excepciones_sin_razon(ruta.read_text(encoding="utf-8")), [])

    def test_apagar_telemetria_dice_por_que_captura_cualquier_excepcion(self):
        fuente = (RAIZ / "src" / "pupila" / "adaptador.py").read_text(encoding="utf-8")
        cuerpo = fuente.split("def apagar_telemetria")[1].split("\ndef ")[0]
        comentario = " ".join(l.strip().lstrip("#").strip() for l in cuerpo.split("\n") if l.strip().startswith("#"))
        for palabra in ("ajeno", "cualquier", "nunca"):
            self.assertIn(palabra, comentario, f"el comentario no dice «{palabra}»")

    CON_COMENTARIO_ARRIBA = "try:\n    f()\n# Es un paquete ajeno: no sé qué lanza y no debe seguir.\nexcept Exception:\n    g()\n"
    CON_COMENTARIO_AL_LADO = "try:\n    f()\nexcept Exception:  # un paquete ajeno: no sé qué lanza y debe parar\n    g()\n"
    CON_COMENTARIO_DENTRO = "try:\n    f()\nexcept Exception:\n    # Un paquete ajeno: no sé qué lanza y debe parar.\n    g()\n"

    def test_un_comentario_arriba_al_lado_o_dentro_vale(self):
        for nombre in ("CON_COMENTARIO_ARRIBA", "CON_COMENTARIO_AL_LADO", "CON_COMENTARIO_DENTRO"):
            with self.subTest(nombre):
                self.assertEqual(repo.excepciones_sin_razon(getattr(self, nombre)), [])

    def test_sin_comentario_se_dice_la_linea(self):
        self.assertEqual(repo.excepciones_sin_razon("try:\n    f()\nexcept Exception as e:\n    g()\n"), [3])

    def test_un_comentario_de_dos_palabras_no_es_una_razon(self):
        self.assertEqual(repo.excepciones_sin_razon("try:\n    f()\n# por si\nexcept Exception:\n    g()\n"), [4])

    def test_un_comentario_que_no_toca_el_except_no_cuenta(self):
        fuente = "# Una razón larga, de más de cinco palabras, pero lejos.\nx = 1\ntry:\n    f()\nexcept Exception:\n    g()\n"
        self.assertEqual(repo.excepciones_sin_razon(fuente), [5])

    def test_el_comentario_de_otro_except_no_vale_para_este(self):
        fuente = ("try:\n    f()\n# Esta es la razón de la primera, que es muy larga.\nexcept Exception:\n    g()\n"
                  "try:\n    f()\nexcept Exception:\n    g()\n")
        self.assertEqual(repo.excepciones_sin_razon(fuente), [8])

    def test_un_except_pelado_y_los_de_baseexception_o_con_tupla_tambien_cuentan(self):
        for cabeza in ("except:", "except BaseException:", "except (OSError, Exception):"):
            with self.subTest(cabeza):
                self.assertEqual(repo.excepciones_sin_razon(f"try:\n    f()\n{cabeza}\n    g()\n"), [3])

    def test_un_except_de_una_clase_concreta_no_pide_razon(self):
        self.assertEqual(repo.excepciones_sin_razon("try:\n    f()\nexcept (OSError, ValueError):\n    g()\n"), [])
        self.assertEqual(repo.excepciones_sin_razon("try:\n    f()\nexcept ErrorDelModelo as e:\n    g()\n"), [])


if __name__ == "__main__":
    unittest.main()
