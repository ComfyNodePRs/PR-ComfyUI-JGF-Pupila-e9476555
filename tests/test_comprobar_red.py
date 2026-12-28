# SPDX-License-Identifier: GPL-3.0-or-later
"""G25 y M1 a M6: el vigilante de red `comprobar_red.py`.

G25 · una función de prueba llama a `socket.create_connection`: el intento queda apuntado con su origen y no sale a la red
M1 · el lector de PNG (biblioteca estándar)           M2 · los cinco envoltorios, uno por uno        M3 · el origen y las rutas acortadas
M4 · el script entero, con `insightface` falso        M5 · el resumen en pantalla                    M6 · nada de mi máquina, nada escrito
O1 a O5 · cargar otro nodo con `--original` deja `sys.path` como estaba
Nada de esto sale a la red: lo que parece una conexión son las del vigilante, que las impide, o las de un destino de ejemplo.
"""
import ast
import errno
import importlib.util
import io
import os
import socket
import subprocess
import sys
import tempfile
import unittest
import urllib.error
import urllib.request
from pathlib import Path
from unittest import mock

import _png
import _repositorio as repo
import _ruta
from _modelo_falso import CONTENIDOS, mundo, puntos_de_una_cara, tabla_de_serie
from pupila import huellas

RAIZ = _ruta.RAIZ
SCRIPT = RAIZ / "comprobar_red.py"
DESTINO = ("ejemplo.invalid", 80)       # «.invalid» no existe nunca (RFC 2606): aunque algo fallara, no llegaría a ningún sitio

try:
    import numpy  # noqa: F401
    HAY_NUMPY = True
except ImportError:
    HAY_NUMPY = False


def cargar_el_script():
    """El script, cargado desde su fichero con un nombre propio (no hace falta que la raíz esté en `sys.path`)."""
    especificacion = importlib.util.spec_from_file_location("comprobar_red_de_prueba", SCRIPT)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


cr = cargar_el_script()


class UnVigilante(unittest.TestCase):
    """Cada prueba instala el suyo y lo quita al acabar (los envoltorios son globales)."""

    def setUp(self):
        self.v = cr.Vigilante()
        self.addCleanup(self.v.quitar)


def intentar(funcion, *args, **kw):
    """Llama y dice qué excepción dio (el vigilante las lanza para impedir el intento)."""
    try:
        return funcion(*args, **kw), None
    except Exception as e:  # noqa: BLE001 — la prueba mira cuál fue, sea cual sea
        return None, e


class G25_El_vigilante_apunta_y_no_deja_pasar(UnVigilante):
    def test_create_connection_queda_apuntada_con_su_origen_y_no_sale_a_la_red(self):
        original = mock.Mock(side_effect=AssertionError("esto habría salido a la red"))
        with mock.patch.object(socket, "create_connection", original), mock.patch.object(socket.socket, "connect", original):
            v = cr.Vigilante()
            self.addCleanup(v.quitar)
            v.instalar()

            def funcion_de_prueba():
                return socket.create_connection(DESTINO, timeout=1)
            _, error = intentar(funcion_de_prueba)
            v.quitar()
        self.assertIsInstance(error, OSError)
        original.assert_not_called()
        self.assertEqual(len(v.intentos), 1)
        intento = v.intentos[0]
        self.assertEqual(intento["funcion"], "socket.create_connection")
        self.assertEqual(intento["destino"], "ejemplo.invalid:80")
        self.assertEqual(intento["ultimas"][-1][2], "funcion_de_prueba")
        self.assertEqual(intento["origen"]["funcion"], "funcion_de_prueba")
        self.assertTrue(intento["origen"]["ruta"].endswith("test_comprobar_red.py"))


class M2_Los_cinco_envoltorios(UnVigilante):
    def setUp(self):
        super().setUp()
        self.originales = {nombre: objeto for nombre, objeto in (
            ("connect", socket.socket.connect), ("connect_ex", socket.socket.connect_ex),
            ("create_connection", socket.create_connection), ("getaddrinfo", socket.getaddrinfo),
            ("urlopen", urllib.request.urlopen))}
        self.v.instalar()

    def test_connect_apunta_y_lo_impide(self):
        s = socket.socket()
        self.addCleanup(s.close)
        _, error = intentar(s.connect, DESTINO)
        self.assertIsInstance(error, ConnectionRefusedError)
        self.assertEqual([(i["funcion"], i["destino"]) for i in self.v.intentos], [("socket.socket.connect", "ejemplo.invalid:80")])

    def test_connect_ex_apunta_y_devuelve_el_error_sin_lanzar(self):
        s = socket.socket()
        self.addCleanup(s.close)
        r, error = intentar(s.connect_ex, ("192.0.2.1", 9))
        self.assertIsNone(error)
        self.assertEqual(r, errno.ECONNREFUSED)
        self.assertEqual([(i["funcion"], i["destino"]) for i in self.v.intentos], [("socket.socket.connect_ex", "192.0.2.1:9")])

    def test_create_connection_apunta_y_lo_impide(self):
        _, error = intentar(socket.create_connection, DESTINO)
        self.assertIsInstance(error, OSError)
        self.assertEqual([(i["funcion"], i["destino"]) for i in self.v.intentos], [("socket.create_connection", "ejemplo.invalid:80")])

    def test_getaddrinfo_apunta_y_lo_impide(self):
        _, error = intentar(socket.getaddrinfo, "ejemplo.invalid", 443)
        self.assertIsInstance(error, socket.gaierror)
        self.assertEqual([(i["funcion"], i["destino"]) for i in self.v.intentos], [("socket.getaddrinfo", "ejemplo.invalid:443")])

    def test_urlopen_apunta_la_direccion_y_lo_impide(self):
        _, error = intentar(urllib.request.urlopen, "https://ejemplo.invalid/pagina")
        self.assertIsInstance(error, urllib.error.URLError)
        self.assertEqual([(i["funcion"], i["destino"]) for i in self.v.intentos],
                         [("urllib.request.urlopen", "https://ejemplo.invalid/pagina")])

    def test_urlopen_con_una_peticion_apunta_su_direccion(self):
        _, error = intentar(urllib.request.urlopen, urllib.request.Request("https://ejemplo.invalid/otra"))
        self.assertIsInstance(error, urllib.error.URLError)
        self.assertEqual(self.v.intentos[0]["destino"], "https://ejemplo.invalid/otra")

    def test_un_destino_que_no_es_el_de_siempre_se_apunta_igual(self):
        intentar(socket.create_connection, ("::1", 80, 0, 0))
        intentar(socket.getaddrinfo, None, 80)
        intentar(socket.create_connection, "no es una tupla")
        self.assertEqual([i["destino"] for i in self.v.intentos], ["::1:80", "None:80", "'no es una tupla'"])

    def test_cada_intento_lleva_su_numero_en_el_orden_en_que_pasaron(self):
        intentar(socket.getaddrinfo, "a.invalid", 1)
        intentar(socket.create_connection, ("b.invalid", 2))
        intentar(urllib.request.urlopen, "https://c.invalid/")
        self.assertEqual([i["numero"] for i in self.v.intentos], [1, 2, 3])
        self.assertEqual([i["destino"] for i in self.v.intentos], ["a.invalid:1", "b.invalid:2", "https://c.invalid/"])

    def test_las_cinco_ultimas_llamadas_y_no_mas_en_orden_de_mas_antigua_a_mas_reciente(self):
        def baja(n):
            return baja(n - 1) if n else socket.create_connection(DESTINO)
        intentar(baja, 8)
        ultimas = self.v.intentos[0]["ultimas"]
        self.assertEqual(len(ultimas), 5)
        self.assertEqual([f[2] for f in ultimas], ["baja"] * 5)
        self.assertTrue(all(isinstance(f[1], int) and f[1] > 0 for f in ultimas))
        self.assertLess(ultimas[0][1], ultimas[-1][1] + 1)

    def test_con_menos_de_cinco_llamadas_salen_las_que_hay(self):
        v = cr.Vigilante(ultimas=5)
        self.assertEqual(v.ultimas, 5)
        intentar(socket.create_connection, DESTINO)
        self.assertLessEqual(len(self.v.intentos[0]["ultimas"]), 5)
        self.assertGreaterEqual(len(self.v.intentos[0]["ultimas"]), 1)

    def test_nada_de_esto_toca_la_red_los_originales_no_se_llaman(self):
        for nombre, parche in (("create_connection", (socket, "create_connection")), ("getaddrinfo", (socket, "getaddrinfo")),
                               ("urlopen", (urllib.request, "urlopen"))):
            with self.subTest(nombre):
                espia = mock.Mock(side_effect=AssertionError("esto habría salido a la red"))
                self.v.quitar()
                with mock.patch.object(*parche, espia):
                    v = cr.Vigilante()
                    v.instalar()
                    try:
                        intentar(getattr(*parche), *(["https://ejemplo.invalid/"] if nombre == "urlopen" else [DESTINO[0], 80] if nombre == "getaddrinfo" else [DESTINO]))
                    finally:
                        v.quitar()
                espia.assert_not_called()
                self.v.instalar()

    def test_quitar_deja_todo_como_estaba(self):
        self.v.quitar()
        self.assertIs(socket.socket.connect, self.originales["connect"])
        self.assertIs(socket.socket.connect_ex, self.originales["connect_ex"])
        self.assertIs(socket.create_connection, self.originales["create_connection"])
        self.assertIs(socket.getaddrinfo, self.originales["getaddrinfo"])
        self.assertIs(urllib.request.urlopen, self.originales["urlopen"])

    def test_instalar_dos_veces_no_pone_dos_envoltorios_y_quitar_dos_veces_no_rompe(self):
        envuelto = socket.create_connection
        self.v.instalar()
        self.assertIs(socket.create_connection, envuelto)
        self.v.quitar()
        self.v.quitar()
        self.assertIs(socket.create_connection, self.originales["create_connection"])

    def test_se_puede_usar_como_bloque_with(self):
        self.v.quitar()
        with cr.Vigilante() as v:
            intentar(socket.create_connection, DESTINO)
            self.assertEqual(len(v.intentos), 1)
        self.assertIs(socket.create_connection, self.originales["create_connection"])
        self.v.instalar()


def _modulo_en(carpeta, ruta_relativa, texto):
    ruta = Path(carpeta) / ruta_relativa
    ruta.parent.mkdir(parents=True, exist_ok=True)
    ruta.write_text(texto, encoding="utf-8")
    return ruta


def _importar(ruta, nombre):
    especificacion = importlib.util.spec_from_file_location(nombre, ruta)
    modulo = importlib.util.module_from_spec(especificacion)
    especificacion.loader.exec_module(modulo)
    return modulo


CODIGO_QUE_CONECTA = "import socket\n\ndef conecta():\n    try:\n        socket.create_connection(('ejemplo.invalid', 80))\n    except OSError:\n        pass\n"


class M3_El_origen_y_las_rutas(UnVigilante):
    def setUp(self):
        super().setUp()
        self.v.instalar()

    def test_un_modulo_dentro_de_una_carpeta_pupila_es_de_pupila(self):
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "pupila/algo.py", CODIGO_QUE_CONECTA), "falso_pupila")
            m.conecta()
        self.assertEqual(self.v.intentos[0]["origen"]["nombre"], "Pupila")

    def test_lo_instalado_con_pip_dentro_de_la_biblioteca_estandar_no_cuenta_como_estandar(self):
        """En el Python de Windows `site-packages` vive dentro de la carpeta de la biblioteca estándar (`Lib`)."""
        marcos = [("/py/Lib/site-packages/paquete_x/__init__.py", 3, "pide"), ("/py/Lib/socket.py", 7, "create_connection")]
        origen = cr.origen_de(marcos, ignorar=("/py/Lib",))
        self.assertEqual((origen["nombre"], origen["linea"]), ("paquete_x", 3))
        marcos = [("/py/Lib/socket.py", 7, "create_connection")]
        self.assertEqual(cr.origen_de(marcos, ignorar=("/py/Lib",))["nombre"], "desconocido")

    def test_un_modulo_de_site_packages_se_llama_como_su_paquete(self):
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "lib/site-packages/albumentations/check.py", CODIGO_QUE_CONECTA), "falso_albumentations")
            m.conecta()
        self.assertEqual(self.v.intentos[0]["origen"]["nombre"], "albumentations")

    def test_lo_que_no_es_de_pupila_no_lo_es_por_colgar_de_una_carpeta_llamada_pupila(self):
        casos = (("/r/pupila/.venv/lib/python3.10/site-packages/albumentations/check_version.py", "albumentations"),
                 ("X:\\pupila\\ComfyUI\\env\\Lib\\site-packages\\onnx\\algo.py", "onnx"),
                 ("X:\\pupila\\ComfyUI\\custom_nodes\\ComfyUI_Otro\\sub\\algo.py", "ComfyUI_Otro"),
                 ("X:\\ComfyUI\\custom_nodes\\pupila\\src\\pupila\\adaptador.py", "Pupila"),
                 ("/r/pupila/tests/algo.py", "Pupila"))
        for ruta, nombre in casos:
            with self.subTest(ruta):
                self.assertEqual(cr.origen_de([(ruta, 3, "f")], ignorar=())["nombre"], nombre)

    def test_la_carpeta_de_este_programa_es_de_pupila_se_llame_como_se_llame(self):
        """`git clone` la deja como `ComfyUI-JGF-Pupila`: lo que cuelga de ella es de Pupila, salvo lo que esté instalado."""
        for dentro, nombre in (("__init__.py", "Pupila"), (".venv/lib/site-packages/onnx/algo.py", "onnx")):
            with self.subTest(dentro):
                self.assertEqual(cr.origen_de([(str(RAIZ / dentro), 3, "f")], ignorar=())["nombre"], nombre)

    def test_un_modulo_suelto_en_site_packages_se_llama_sin_su_extension(self):
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "lib/site-packages/suelto.py", CODIGO_QUE_CONECTA), "falso_suelto")
            m.conecta()
        self.assertEqual(self.v.intentos[0]["origen"]["nombre"], "suelto")

    def test_otro_nodo_de_custom_nodes_se_llama_como_su_carpeta(self):
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "custom_nodes/ComfyUI_Otro/__init__.py", CODIGO_QUE_CONECTA), "falso_otro")
            m.conecta()
        self.assertEqual(self.v.intentos[0]["origen"]["nombre"], "ComfyUI_Otro")

    def test_lo_de_la_biblioteca_estandar_no_es_el_origen_es_quien_lo_llamo(self):
        # `urllib.request.urlopen` pasa por la biblioteca estándar antes de llegar al socket; el origen es el que llamó a `urlopen`.
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "lib/site-packages/paquete_x/q.py",
                                     "import urllib.request\n\ndef pide():\n    try:\n        urllib.request.urlopen('https://ejemplo.invalid/')\n"
                                     "    except OSError:\n        pass\n"), "falso_x")
            m.pide()
        self.assertEqual(self.v.intentos[0]["origen"]["nombre"], "paquete_x")

    def test_el_origen_dice_fichero_linea_y_funcion(self):
        with tempfile.TemporaryDirectory() as t:
            m = _importar(_modulo_en(t, "pupila/algo.py", CODIGO_QUE_CONECTA), "falso_pupila_2")
            m.conecta()
        o = self.v.intentos[0]["origen"]
        self.assertEqual((os.path.basename(o["ruta"]), o["linea"], o["funcion"]), ("algo.py", 5, "conecta"))

    def test_origen_de_con_marcos_a_mano(self):
        marcos = [("/a/lib/site-packages/uno/x.py", 3, "f"), ("/a/lib/python3/socket.py", 10, "create_connection")]
        origen = cr.origen_de(marcos, ignorar=("/a/lib/python3",))
        self.assertEqual((origen["nombre"], origen["linea"], origen["funcion"]), ("uno", 3, "f"))

    def test_origen_de_sin_nada_que_no_sea_estandar_dice_desconocido(self):
        origen = cr.origen_de([("/a/lib/python3/socket.py", 10, "f")], ignorar=("/a/lib/python3",))
        self.assertEqual(origen["nombre"], "desconocido")

    def test_origen_con_rutas_de_windows(self):
        marcos = [("X:\\ComfyUI\\python_embeded\\Lib\\site-packages\\onnx\\algo.py", 3, "f")]
        self.assertEqual(cr.origen_de(marcos, ignorar=())["nombre"], "onnx")

    def test_acortar_ruta_cambia_la_raiz_mas_larga_por_su_etiqueta(self):
        raices = [("/r/inicio", "<inicio>"), ("/r/inicio/ComfyUI", "<ComfyUI>"), ("/r/py", "<python>")]
        self.assertEqual(cr.acortar_ruta("/r/inicio/ComfyUI/main.py", raices), "<ComfyUI>/main.py")
        self.assertEqual(cr.acortar_ruta("/r/inicio/otra/cosa.py", raices), "<inicio>/otra/cosa.py")
        self.assertEqual(cr.acortar_ruta("/r/py/lib/x.py", raices), "<python>/lib/x.py")
        self.assertEqual(cr.acortar_ruta("/otro/sitio/x.py", raices), "/otro/sitio/x.py")

    def test_acortar_ruta_no_confunde_carpetas_que_empiezan_igual(self):
        self.assertEqual(cr.acortar_ruta("/r/inicio2/x.py", [("/r/inicio", "<inicio>")]), "/r/inicio2/x.py")

    def test_acortar_ruta_con_barras_de_windows(self):
        self.assertEqual(cr.acortar_ruta("X:\\Mis cosas\\ComfyUI\\main.py", [("X:\\Mis cosas\\ComfyUI", "<ComfyUI>")]), "<ComfyUI>/main.py")


class M5_La_salida_redirigida(unittest.TestCase):
    def test_redirigida_a_un_fichero_en_windows_la_salida_no_se_corta_en_la_flecha(self):
        fichero = io.BytesIO()
        flujo = io.TextIOWrapper(fichero, encoding="cp1252")
        cr.preparar_la_salida(flujo)
        print("socket.create_connection → ejemplo.invalid:80 · conexión", file=flujo, flush=True)
        self.assertEqual(fichero.getvalue().decode("cp1252").strip(), "socket.create_connection ? ejemplo.invalid:80 · conexión")

    def test_el_programa_lanzado_de_verdad_llega_al_final_del_resumen(self):
        """Sin carpeta de ComfyUI para antes de necesitar `numpy`; la «→» va en el nombre de la imagen, que sale en el resumen."""
        with tempfile.TemporaryDirectory() as t:
            r = subprocess.run([sys.executable, "-B", str(SCRIPT), "--comfyui", str(Path(t, "no-existe")), "--imagen", "foto→.png"],
                               env=dict(os.environ, PYTHONIOENCODING="cp1252"), capture_output=True, check=False)
        lineas = r.stdout.decode("cp1252").splitlines()
        self.assertEqual((r.returncode, r.stderr), (2, b""))
        self.assertIn("Imagen: foto?.png", lineas)
        self.assertEqual(lineas[-1], "Con origen en Pupila: 0 · de otros: 0")


class M1_El_lector_de_PNG(unittest.TestCase):
    def _leer(self, datos):
        with tempfile.TemporaryDirectory() as t:
            ruta = Path(t) / "imagen.png"
            ruta.write_bytes(datos)
            return cr.leer_png(str(ruta))

    def test_rgb_con_cada_uno_de_los_cinco_filtros(self):
        filas = _png.degradado(7, 6)
        for filtro in range(5):
            with self.subTest(filtro):
                ancho, alto, datos = self._leer(_png.png_bytes(7, 6, filas, 2, filtros=(filtro,)))
                self.assertEqual((ancho, alto), (7, 6))
                self.assertEqual(bytes(datos), b"".join(filas))

    def test_los_filtros_mezclados_fila_a_fila(self):
        filas = _png.degradado(9, 10)
        _, _, datos = self._leer(_png.png_bytes(9, 10, filas, 2, filtros=(1, 2, 3, 4, 0)))
        self.assertEqual(bytes(datos), b"".join(filas))

    def test_rgba_pierde_el_alfa(self):
        filas = _png.degradado(5, 4, 4)
        _, _, datos = self._leer(_png.png_bytes(5, 4, filas, 6, filtros=(4,)))
        esperado = b"".join(bytes(f[i] for i in range(len(f)) if i % 4 != 3) for f in filas)
        self.assertEqual(bytes(datos), esperado)

    def test_gris_se_repite_en_los_tres_canales(self):
        filas = _png.degradado(5, 4, 1)
        _, _, datos = self._leer(_png.png_bytes(5, 4, filas, 0, filtros=(1,)))
        self.assertEqual(bytes(datos), b"".join(bytes(v for v in f for _ in range(3)) for f in filas))

    def test_gris_con_alfa_pierde_el_alfa(self):
        filas = _png.degradado(5, 4, 2)
        _, _, datos = self._leer(_png.png_bytes(5, 4, filas, 4, filtros=(2,)))
        self.assertEqual(bytes(datos), b"".join(bytes(f[i] for i in range(0, len(f), 2) for _ in range(3)) for f in filas))

    def test_paleta(self):
        paleta = [(255, 0, 0), (0, 255, 0), (0, 0, 255)]
        filas = [bytes([0, 1, 2, 1]), bytes([2, 2, 0, 0])]
        _, _, datos = self._leer(_png.png_bytes(4, 2, filas, 3, paleta=paleta))
        esperado = b"".join(bytes(v for i in f for v in paleta[i]) for f in filas)
        self.assertEqual(bytes(datos), esperado)

    def test_lo_que_no_sabe_leer_lo_dice(self):
        filas = _png.degradado(4, 4)
        casos = (("16 bits", _png.png_bytes(4, 4, [b"\x00" * 24] * 4, 2, profundidad=16), "8 bits"),
                 ("entrelazado", _png.png_bytes(4, 4, filas, 2, entrelazado=1), "entrelazado"),
                 ("no es un PNG", b"GIF89a" + b"\x00" * 40, "PNG"),
                 ("JPEG", b"\xff\xd8\xff\xe0" + b"\x00" * 40, "convierte la imagen a PNG"),
                 ("vacío", b"", "PNG"))
        for nombre, datos, frase in casos:
            with self.subTest(nombre):
                with self.assertRaises(ValueError) as e:
                    self._leer(datos)
                self.assertIn(frase, str(e.exception))

    def test_un_png_cortado_o_con_la_suma_mal_se_dice(self):
        bueno = _png.png_bytes(4, 4, _png.degradado(4, 4), 2)
        for nombre, datos in (("cortado", bueno[:-20]), ("suma mal", bueno[:40] + bytes([bueno[40] ^ 1]) + bueno[41:])):
            with self.subTest(nombre), self.assertRaises(ValueError):
                self._leer(datos)

    def test_un_fichero_que_no_existe_es_un_error_que_dice_cual(self):
        with self.assertRaises(ValueError) as e:
            cr.leer_png("no-existe.png")
        self.assertIn("no-existe.png", str(e.exception))

    @unittest.skipUnless(HAY_NUMPY, "sin numpy")
    def test_a_imagen_da_lo_que_espera_el_adaptador(self):
        filas = _png.degradado(5, 4)
        ancho, alto, datos = self._leer(_png.png_bytes(5, 4, filas, 2))
        imagen = cr.a_imagen(ancho, alto, datos)
        self.assertEqual((imagen["ancho"], imagen["alto"]), (5, 4))
        self.assertEqual(tuple(imagen["pixeles"].shape), (4, 5, 3))
        self.assertEqual(str(imagen["pixeles"].dtype), "float32")
        self.assertAlmostEqual(float(imagen["pixeles"][0, 1, 0]), filas[0][3] / 255.0, places=6)


def _entorno_falso(raiz, con_png=True, contenidos=None):
    """Una «carpeta de ComfyUI» con los dos ficheros de mentira y, si se quiere, una imagen PNG. Devuelve (comfyui, imagen)."""
    carpeta = Path(raiz) / "ComfyUI"
    modelos = carpeta / "models" / "insightface" / "models" / "buffalo_l"
    modelos.mkdir(parents=True)
    for nombre, datos in (contenidos or CONTENIDOS).items():
        (modelos / nombre).write_bytes(datos)
    imagen = Path(raiz) / "cara.png"
    if con_png:
        imagen.write_bytes(_png.png_bytes(8, 6, _png.degradado(8, 6), 2))
    return carpeta, imagen


def lanzar(argumentos, entorno=None, **mundo_kw):
    """Corre `main` con el mundo falso y las huellas de serie de mentira; devuelve (código, texto en pantalla, mundo).
    `entorno` son variables de entorno que se ponen cuando el mundo falso ya ha limpiado las suyas."""
    lineas = []
    with mundo(**mundo_kw) as m, mock.patch.dict(huellas.HUELLAS_DE_SERIE, tabla_de_serie()), mock.patch.dict(os.environ, entorno or {}):
        codigo = cr.main(argumentos, salida=lineas.append)
    return codigo, "\n".join(lineas), m


def _una_cara(img, tam):
    return [[2, 1, 7, 5, 0.97]]


@unittest.skipUnless(HAY_NUMPY, "sin numpy: el script le da los píxeles al adaptador con numpy")
class M4_El_script_entero(unittest.TestCase):
    def _correr(self, extra=(), con_png=True, contenidos=None, entorno=None, **mundo_kw):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz, con_png, contenidos)
            mundo_kw.setdefault("detecciones", _una_cara)
            mundo_kw.setdefault("puntos", lambda img, face: puntos_de_una_cara(tuple(face.bbox)))
            return lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen), *extra], entorno, **mundo_kw) + (raiz,)

    def test_sin_intentos_sale_con_cero_y_lo_dice(self):
        codigo, texto, m, _ = self._correr()
        self.assertEqual(codigo, 0, texto)
        self.assertIn("Intentos de conexión: 0", texto)
        self.assertIn("Caras detectadas: 1", texto)
        self.assertEqual(len(m.modelos_creados), 2)

    def test_un_intento_de_quien_sea_sale_con_uno_y_se_cuenta(self):
        def detecta_y_conecta(img, tam):
            intentar(socket.create_connection, DESTINO)
            return _una_cara(img, tam)
        codigo, texto, _, _ = self._correr(detecciones=detecta_y_conecta)
        self.assertEqual(codigo, 1, texto)
        self.assertIn("Intentos de conexión: 1", texto)
        self.assertIn("socket.create_connection → ejemplo.invalid:80", texto)

    def test_el_vigilante_se_quita_al_acabar_aunque_el_modelo_falle(self):
        antes = (socket.create_connection, socket.getaddrinfo, urllib.request.urlopen, socket.socket.connect)
        self._correr(contenidos={"det_10g.onnx": b"cambiado", "2d106det.onnx": CONTENIDOS["2d106det.onnx"]})
        self.assertEqual((socket.create_connection, socket.getaddrinfo, urllib.request.urlopen, socket.socket.connect), antes)

    def test_un_modelo_que_no_es_el_de_serie_sale_con_dos_y_dice_el_mensaje_tal_cual(self):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz)
            (comfyui / "models" / "insightface" / "models" / "buffalo_l" / "det_10g.onnx").write_bytes(b"cambiado")
            codigo, texto, m = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)])
        self.assertEqual(codigo, 2)
        self.assertIn("Pupila no carga el modelo: la huella de det_10g.onnx no coincide.", texto)
        self.assertIn("Intentos de conexión: 0", texto)
        self.assertEqual(m.llamadas_a_get_model, [])

    def test_sin_la_carpeta_del_modelo_sale_con_dos_y_dice_cual(self):
        with tempfile.TemporaryDirectory() as raiz:
            lineas = []
            with mundo(), mock.patch.dict(huellas.HUELLAS_DE_SERIE, tabla_de_serie()):
                codigo = cr.main(["--comfyui", str(Path(raiz) / "no-hay"), "--imagen", str(Path(raiz) / "x.png")], salida=lineas.append)
        self.assertEqual(codigo, 2)
        self.assertIn("buffalo_l", "\n".join(lineas))

    def test_una_imagen_que_no_es_png_sale_con_dos_y_dice_que_la_convierta(self):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz, con_png=False)
            imagen.write_bytes(b"\xff\xd8\xff\xe0" + b"\x00" * 30)
            codigo, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)])
        self.assertEqual(codigo, 2)
        self.assertIn("convierte la imagen a PNG", texto)

    def test_carga_la_carpeta_de_modelos_que_dice_el_usuario_y_ninguna_otra(self):
        _, _, m, _ = self._correr()
        self.assertEqual(sorted(os.path.basename(r[0]) for r in m.llamadas_a_get_model), ["2d106det.onnx", "det_10g.onnx"])

    def test_el_entorno_que_dice_pupila_sale_en_el_resumen(self):
        _, texto, _, _ = self._correr()
        self.assertIn("Entorno: insightface 0.7.3 · onnxruntime 1.22.0", texto)

    def test_la_variable_se_dice_como_estaba_antes_de_empezar(self):
        _, texto, _, _ = self._correr(entorno={"NO_ALBUMENTATIONS_UPDATE": "0"})
        self.assertIn("Variable NO_ALBUMENTATIONS_UPDATE antes de empezar: 0", texto)
        _, texto, _, _ = self._correr()
        self.assertIn("Variable NO_ALBUMENTATIONS_UPDATE antes de empezar: sin definir", texto)

    def test_el_original_se_carga_vigilado_y_sus_intentos_cuentan(self):
        with tempfile.TemporaryDirectory() as t:
            original = Path(t) / "ComfyUI_Original"
            _modulo_en(original, "__init__.py", CODIGO_QUE_CONECTA + "\nconecta()\n")
            codigo, texto, _, _ = self._correr(["--original", str(original)])
        self.assertEqual(codigo, 1, texto)
        self.assertIn("ComfyUI_Original", texto)
        self.assertIn("Intentos de conexión: 1", texto)

    def test_un_original_que_no_carga_se_dice_y_el_resto_sigue(self):
        with tempfile.TemporaryDirectory() as t:
            original = Path(t) / "ComfyUI_Original"
            _modulo_en(original, "__init__.py", "raise RuntimeError('no arranca')\n")
            codigo, texto, _, _ = self._correr(["--original", str(original)])
        self.assertEqual(codigo, 0, texto)
        self.assertIn("El otro nodo no cargó: RuntimeError: no arranca", texto)
        self.assertIn("Caras detectadas: 1", texto)

    def test_sin_argumentos_sale_con_dos_y_dice_lo_que_falta(self):
        lineas = []
        codigo = cr.main([], salida=lineas.append)
        self.assertEqual(codigo, 2)
        self.assertIn("--comfyui", "\n".join(lineas))

    def test_la_ayuda_sale_con_cero(self):
        lineas = []
        self.assertEqual(cr.main(["--help"], salida=lineas.append), 0)
        self.assertIn("--imagen", "\n".join(lineas))

    def test_con_un_rechazo_del_modelo_el_resumen_tambien_sale(self):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz)
            (comfyui / "models" / "insightface" / "models" / "buffalo_l" / "2d106det.onnx").write_bytes(b"x")
            _, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)])
        self.assertIn("comprobar_red.py · resumen", texto)


@unittest.skipUnless(HAY_NUMPY, "sin numpy")
class M5_El_resumen_en_pantalla(unittest.TestCase):
    def _con_dos_intentos(self):
        def detecta(img, tam):
            intentar(socket.create_connection, DESTINO)
            intentar(urllib.request.urlopen, "https://ejemplo.invalid/consulta")
            return _una_cara(img, tam)
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz)
            _, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)], detecciones=detecta,
                                 puntos=lambda img, face: puntos_de_una_cara(tuple(face.bbox)))
        return texto

    def test_cada_intento_dice_funcion_destino_origen_y_las_ultimas_llamadas(self):
        texto = self._con_dos_intentos()
        self.assertIn("Intentos de conexión: 2", texto)
        self.assertRegex(texto, r"(?m)^  1\. socket\.create_connection → ejemplo\.invalid:80$")
        self.assertRegex(texto, r"(?m)^  2\. urllib\.request\.urlopen → https://ejemplo\.invalid/consulta$")
        self.assertEqual(texto.count("     origen: "), 2)
        self.assertEqual(texto.count("     últimas llamadas (de la más antigua a la más reciente):"), 2)
        self.assertRegex(texto, r"(?m)^       - .+:\d+ en detecta$")

    def test_el_resumen_cuenta_los_de_pupila_y_los_de_otros_por_separado(self):
        # Quien conecta vive en una carpeta temporal y no aquí: si el repositorio está en una carpeta llamada «pupila», todo lo que
        # hay en ella cuenta como de Pupila, también estas pruebas.
        with tempfile.TemporaryDirectory() as t:
            de_otro = _importar(_modulo_en(t, "custom_nodes/ComfyUI_Otro/__init__.py", CODIGO_QUE_CONECTA), "falso_otro_del_resumen")
            de_pupila = _importar(_modulo_en(t, "pupila/algo.py", CODIGO_QUE_CONECTA), "falso_pupila_del_resumen")

            def detecta(img, tam):
                de_otro.conecta()
                de_otro.conecta()
                de_pupila.conecta()
                return _una_cara(img, tam)
            comfyui, imagen = _entorno_falso(t)
            _, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)], detecciones=detecta,
                                 puntos=lambda img, face: puntos_de_una_cara(tuple(face.bbox)))
        self.assertIn("Con origen en Pupila: 1 · de otros: 2", texto)

    def test_sin_intentos_no_hay_lista_ni_ultimas_llamadas(self):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz)
            _, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)], detecciones=_una_cara,
                                 puntos=lambda img, face: puntos_de_una_cara(tuple(face.bbox)))
        self.assertIn("Intentos de conexión: 0", texto)
        self.assertNotIn("últimas llamadas", texto)
        self.assertIn("Con origen en Pupila: 0 · de otros: 0", texto)

    def test_el_resumen_no_lleva_la_carpeta_del_usuario_la_cambia_por_su_etiqueta(self):
        texto = self._con_dos_intentos()
        self.assertIn("Carpeta del modelo: <ComfyUI>/models/insightface/models/buffalo_l", texto)
        self.assertNotIn(tempfile.gettempdir(), texto)

    def test_ni_los_mensajes_de_error_llevan_la_carpeta_del_usuario(self):
        with tempfile.TemporaryDirectory() as raiz:
            comfyui, imagen = _entorno_falso(raiz)
            (comfyui / "models" / "insightface" / "models" / "buffalo_l" / "det_10g.onnx").write_bytes(b"cambiado")
            codigo, texto, _ = lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)])
        self.assertEqual(codigo, 2)
        self.assertIn("<ComfyUI>/models/insightface/models/buffalo_l", texto.replace("\\", "/"))
        self.assertNotIn(tempfile.gettempdir(), texto)

    def test_acortar_texto_cambia_cada_aparicion_de_cada_raiz(self):
        raices = [("/r/uno", "<uno>"), ("/r", "<r>")]
        self.assertEqual(cr.acortar_texto("a /r/uno/x y /r/otro/y y /r/uno", raices), "a <uno>/x y <r>/otro/y y <uno>")

    def test_el_resumen_empieza_y_acaba_donde_debe(self):
        lineas = self._con_dos_intentos().split("\n")
        self.assertEqual(lineas[0], "comprobar_red.py · resumen")
        self.assertTrue(lineas[-1].startswith("Con origen en Pupila:"))

    def test_resumen_con_un_vigilante_a_mano(self):
        v = cr.Vigilante()
        v.intentos.append({"numero": 1, "funcion": "socket.getaddrinfo", "destino": "a.invalid:1",
                           "origen": {"nombre": "Pupila", "ruta": "/r/pupila/x.py", "linea": 4, "funcion": "f"},
                           "ultimas": [("/r/pupila/x.py", 4, "f")]})
        texto = "\n".join(cr.resumen(v, entorno=["Entorno: de prueba"], caras=1, raices=[("/r", "<r>")], variable="1"))
        self.assertIn("  1. socket.getaddrinfo → a.invalid:1", texto)
        self.assertIn("     origen: Pupila (<r>/pupila/x.py:4 en f)", texto)
        self.assertIn("       - <r>/pupila/x.py:4 en f", texto)
        self.assertIn("Con origen en Pupila: 1 · de otros: 0", texto)
        self.assertIn("Entorno: de prueba", texto)


class M6_Nada_de_mi_maquina_y_nada_escrito(unittest.TestCase):
    # Las rutas que no pueden aparecer, escritas en dos trozos para que esta misma prueba no las lleve.
    PATRONES = ("/ho" + "me/", "/Us" + "ers/", "C:" + "\\", "D:" + "\\", "/mn" + "t/", "/tm" + "p/", "/ro" + "ot", "/op" + "t/", "/va" + "r/")

    def _sin_rutas(self, texto, donde):
        for patron in self.PATRONES:
            self.assertNotIn(patron, texto, f"{donde} lleva una ruta de máquina ({patron!r})")

    def test_el_script_no_lleva_ninguna(self):
        self._sin_rutas(SCRIPT.read_text(encoding="utf-8"), "comprobar_red.py")

    def test_su_ayuda_no_lleva_ninguna(self):
        self._sin_rutas(cr.crear_parser().format_help(), "la ayuda")

    def test_sus_pruebas_no_llevan_ninguna(self):
        for nombre in ("test_comprobar_red.py", "_png.py"):
            self._sin_rutas((RAIZ / "tests" / nombre).read_text(encoding="utf-8"), nombre)

    def test_la_ayuda_usa_marcadores_y_dice_los_tres_argumentos(self):
        ayuda = cr.crear_parser().format_help()
        for texto in ("--comfyui", "--imagen", "--original", "<carpeta de ComfyUI>"):
            self.assertIn(texto, ayuda)

    def test_solo_biblioteca_estandar_al_cargar_y_numpy_solo_dentro_de_una_funcion(self):
        arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        arriba = [n for n in arbol.body if isinstance(n, (ast.Import, ast.ImportFrom))]
        nombres = {a.name.split(".")[0] for n in arriba for a in (n.names if isinstance(n, ast.Import) else [ast.alias(name=n.module or "")])}
        self.assertLessEqual(nombres, sys.stdlib_module_names)
        self.assertEqual(repo.problemas_de_importacion_en_el_modulo(SCRIPT.read_text(encoding="utf-8"), ("numpy", "insightface", "onnxruntime")), [])

    def test_el_script_esta_en_la_capa_del_vigilante_y_cumple_sus_fronteras(self):
        self.assertEqual(repo.capa_de("comprobar_red.py"), "vigilante")
        self.assertEqual(repo.problemas_de_las_capas(RAIZ, ["comprobar_red.py"]), [])

    def test_apaga_los_pyc_antes_de_importar_nada_del_paquete(self):
        fuente = SCRIPT.read_text(encoding="utf-8")
        self.assertIn("sys.dont_write_bytecode = True", fuente)
        self.assertLess(fuente.index("sys.dont_write_bytecode = True"), fuente.index("def main"))
        self.assertTrue(sys.dont_write_bytecode)

    def test_no_abre_ningun_fichero_para_escribir(self):
        arbol = ast.parse(SCRIPT.read_text(encoding="utf-8"))
        for n in ast.walk(arbol):
            if isinstance(n, ast.Call) and getattr(n.func, "id", "") == "open":
                modo = n.args[1].value if len(n.args) > 1 and isinstance(n.args[1], ast.Constant) else "r"
                self.assertEqual(modo, "rb", "el script solo abre ficheros para leer, en binario")
        for n in ast.walk(arbol):
            if isinstance(n, ast.Attribute):
                self.assertNotIn(n.attr, ("write_text", "write_bytes", "mkdir", "makedirs", "rename", "remove", "unlink", "rmtree"))

    @unittest.skipUnless(HAY_NUMPY, "sin numpy")
    def test_una_pasada_entera_no_deja_ficheros_nuevos_ni_en_la_carpeta_de_comfyui_ni_en_la_de_trabajo(self):
        with tempfile.TemporaryDirectory() as raiz, tempfile.TemporaryDirectory() as trabajo:
            comfyui, imagen = _entorno_falso(raiz)
            # del disco a pelo y no de `ficheros_del_zip`: lo que el script escriba, aunque lo ignore git, es una escritura
            antes = repo.ficheros_del_disco(raiz), repo.ficheros_del_disco(trabajo), repo.ficheros_del_disco(RAIZ / "src")
            viejo = os.getcwd()
            os.chdir(trabajo)
            try:
                lanzar(["--comfyui", str(comfyui), "--imagen", str(imagen)], detecciones=_una_cara,
                       puntos=lambda img, face: puntos_de_una_cara(tuple(face.bbox)))
            finally:
                os.chdir(viejo)
            despues = repo.ficheros_del_disco(raiz), repo.ficheros_del_disco(trabajo), repo.ficheros_del_disco(RAIZ / "src")
        self.assertEqual(antes, despues)

def _nodo_original(raiz, cuerpo="import sys\nVISTO_EN_LA_CARGA = list(sys.path)\n"):
    carpeta = Path(raiz) / "original"
    carpeta.mkdir()
    (carpeta / "__init__.py").write_text(cuerpo, encoding="utf-8")
    return carpeta


class UnCargador(unittest.TestCase):
    def setUp(self):
        self._camino = list(sys.path)
        self._modulos = dict(sys.modules)
        self.addCleanup(self._restaurar)

    def _restaurar(self):
        sys.path[:] = self._camino
        for nombre in set(sys.modules) - set(self._modulos):
            del sys.modules[nombre]


class O1_Si_la_carpeta_de_ComfyUI_ya_estaba(UnCargador):
    def test_sigue_donde_estaba_y_el_camino_queda_identico(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t)
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a", "b", comfyui, "c", "d"]
            antes = list(sys.path)
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, antes)
            self.assertEqual(sys.path.index(comfyui), 2)

    def test_tambien_si_el_original_falla(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t, "raise RuntimeError('el original se cae')\n")
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a", comfyui, "c"]
            with self.assertRaises(RuntimeError):
                cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, ["a", comfyui, "c"])

    def test_estando_dos_veces_quedan_las_dos(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t)
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = [comfyui, "b", comfyui]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, [comfyui, "b", comfyui])


class O2_Si_la_carpeta_de_ComfyUI_no_estaba(UnCargador):
    def test_durante_la_carga_esta_y_al_acabar_no_queda(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t)
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a", "b"]
            cr._cargar_el_original(str(original), comfyui)
            visto = sys.modules["nodo_original_vigilado"].VISTO_EN_LA_CARGA
            self.assertEqual(visto[0], comfyui)          # el original ve la carpeta, la primera, para `folder_paths`
            self.assertEqual(sys.path, ["a", "b"])

    def test_no_queda_aunque_el_original_falle(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t, "raise RuntimeError('el original se cae')\n")
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a", "b"]
            with self.assertRaises(RuntimeError):
                cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, ["a", "b"])

    def test_lo_que_el_original_deja_en_el_camino_no_se_toca(self):
        """Solo se quita lo que añadió el script: una entrada que el propio original añada se queda."""
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t, "import sys\nsys.path.append('puesta-por-el-original')\n")
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a"]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, ["a", "puesta-por-el-original"])


class O3_El_original_pone_otra_copia(UnCargador):
    def _con_marca(self, t, cuerpo):
        class Marca(str):
            pass
        comfyui = os.path.join(t, "ComfyUI")
        marca = Marca(comfyui)
        sys.modules["marca_del_original"] = type("M", (), {"MARCA": marca})
        original = _nodo_original(t, cuerpo)
        return comfyui, marca, original

    def test_si_la_pone_la_primera_se_queda_la_suya_y_se_va_la_del_script(self):
        with tempfile.TemporaryDirectory() as t:
            comfyui, marca, original = self._con_marca(
                t, "import sys\nsys.path.insert(0, sys.modules['marca_del_original'].MARCA)\n")
            sys.path[:] = ["a", "b"]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, [comfyui, "a", "b"])
            self.assertIs(sys.path[0], marca)

    def test_si_la_pone_al_final_se_queda_al_final_y_se_va_la_del_script(self):
        with tempfile.TemporaryDirectory() as t:
            comfyui, marca, original = self._con_marca(
                t, "import sys\nsys.path.append(sys.modules['marca_del_original'].MARCA)\n")
            sys.path[:] = ["a", "b"]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, ["a", "b", comfyui])
            self.assertIs(sys.path[-1], marca)

    def test_si_la_pone_y_luego_falla_el_original_pasa_lo_mismo(self):
        with tempfile.TemporaryDirectory() as t:
            comfyui, marca, original = self._con_marca(
                t, "import sys\nsys.path.insert(0, sys.modules['marca_del_original'].MARCA)\nraise RuntimeError('se cae')\n")
            sys.path[:] = ["a"]
            with self.assertRaises(RuntimeError):
                cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, [comfyui, "a"])
            self.assertIs(sys.path[0], marca)

    def test_si_el_original_rehace_el_camino_con_copias_no_se_quita_nada_mas(self):
        """Si el original sustituye las entradas por copias, la del script ya no se puede reconocer: no se borra ninguna."""
        with tempfile.TemporaryDirectory() as t:
            comfyui = os.path.join(t, "ComfyUI")
            original = _nodo_original(t, "import sys\nsys.path[:] = [str(p) for p in sys.path]\n")
            sys.path[:] = ["a"]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.path, [comfyui, "a"])


class O5_Si_ya_estaba_no_se_toca_ni_durante_la_carga(UnCargador):
    def test_el_original_ve_el_camino_tal_como_estaba(self):
        with tempfile.TemporaryDirectory() as t:
            original = _nodo_original(t)
            comfyui = os.path.join(t, "ComfyUI")
            sys.path[:] = ["a", comfyui, "c"]
            cr._cargar_el_original(str(original), comfyui)
            self.assertEqual(sys.modules["nodo_original_vigilado"].VISTO_EN_LA_CARGA, ["a", comfyui, "c"])


class O4_La_carpeta_de_ComfyUI_sirve_para_importar_mientras_carga(UnCargador):
    def test_un_modulo_de_esa_carpeta_se_importa_desde_el_original(self):
        with tempfile.TemporaryDirectory() as t:
            comfyui = Path(t) / "ComfyUI"
            comfyui.mkdir()
            (comfyui / "folder_paths_de_prueba.py").write_text("VALOR = 42\n", encoding="utf-8")
            original = _nodo_original(t, "import folder_paths_de_prueba\nVISTO = folder_paths_de_prueba.VALOR\n")
            sys.path[:] = ["a"]
            cr._cargar_el_original(str(original), str(comfyui))
            self.assertEqual(sys.modules["nodo_original_vigilado"].VISTO, 42)
            self.assertEqual(sys.path, ["a"])


if __name__ == "__main__":
    unittest.main()
