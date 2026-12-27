# SPDX-License-Identifier: GPL-3.0-or-later
"""F3, F6, F7, G1 a G24, I1, I2 y L4: el adaptador con `insightface` y `onnxruntime` falsos."""
import builtins
import importlib.abc
import importlib.machinery
import os
import re
import subprocess
import sys
import types
import unittest
import unittest.mock
import urllib.request
from pathlib import Path
from unittest import mock

import _repositorio as repo
import _ruta
from _modelo_falso import CONTENIDOS, carpeta_de_modelos, huella_de, mundo, tabla_de_serie
from pupila import adaptador, huellas
from pupila.huellas import ErrorDelModelo

DET, PUNTOS = "det_10g.onnx", "2d106det.onnx"


def cargar(carpeta, de_serie=None):
    return adaptador.cargar_modelos(str(carpeta), tabla_de_serie() if de_serie is None else de_serie)


def cambiar_un_byte(ruta):
    datos = bytearray(Path(ruta).read_bytes())
    datos[len(datos) // 2] ^= 0x01
    Path(ruta).write_bytes(bytes(datos))


class F3_Carpeta_inexistente(unittest.TestCase):
    def test_error_con_la_ruta_y_la_frase_y_sin_tocar_la_red(self):
        llamadas = []

        def prohibida(nombre):
            def falsa(*a, **k):
                llamadas.append(nombre)
                raise AssertionError(f"alguien llamó a {nombre}")
            return falsa

        objetivos = ("socket.socket.connect", "socket.socket.connect_ex", "socket.create_connection", "socket.getaddrinfo",
                     "urllib.request.urlopen")
        parches = [mock.patch(o, prohibida(o)) for o in objetivos]
        for p in parches:
            p.start()
            self.addCleanup(p.stop)
        self.assertIs(urllib.request.urlopen, urllib.request.urlopen)
        with mundo(), self.assertRaises(ErrorDelModelo) as e:
            adaptador.cargar_modelos("/no/existe/models/buffalo_l", tabla_de_serie())
        self.assertIn("/no/existe/models/buffalo_l", str(e.exception))
        self.assertIn("Pupila no descarga modelos", str(e.exception))
        self.assertEqual(llamadas, [])

    def test_una_carpeta_que_es_un_fichero_tampoco_vale(self):
        with carpeta_de_modelos() as carpeta, mundo(), self.assertRaises(ErrorDelModelo) as e:
            adaptador.cargar_modelos(str(carpeta / DET), tabla_de_serie())
        self.assertIn("Pupila no descarga modelos", str(e.exception))


class F6_Matriz_de_68_puntos(unittest.TestCase):
    def test_68_puntos_es_un_error_claro_y_no_un_index_error(self):
        with self.assertRaises(ErrorDelModelo) as e:
            adaptador.comprobar_matriz_de_puntos([(0.0, 0.0)] * 68)
        self.assertIn("106", str(e.exception))
        self.assertIn("68", str(e.exception))

    def test_una_matriz_vacia_dice_que_no_tiene_columnas(self):
        with self.assertRaises(ErrorDelModelo) as e:
            adaptador.comprobar_matriz_de_puntos([])
        self.assertIn("llegaron 0", str(e.exception))
        self.assertIn("columnas: ninguna", str(e.exception))

    def test_106_por_2_vale_y_vuelve_la_misma(self):
        matriz = [(float(k), float(k)) for k in range(106)]
        self.assertIs(adaptador.comprobar_matriz_de_puntos(matriz), matriz)

    def test_106_por_3_y_lo_que_no_es_una_matriz_tambien_fallan_claro(self):
        for malo in ([(0, 0, 0)] * 106, None, 5, [1] * 106):
            with self.subTest(malo=malo), self.assertRaises(ErrorDelModelo):
                adaptador.comprobar_matriz_de_puntos(malo)


class F7_Falta_un_paquete(unittest.TestCase):
    def _sin(self, paquete):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            sys.modules[paquete] = None  # `import` falla como si no estuviera instalado
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        return e.exception, m

    def test_sin_insightface(self):
        error, m = self._sin("insightface")
        self.assertIn("falta insightface: instálalo en el entorno de tu ComfyUI; Pupila no instala nada", str(error))
        self.assertNotIsInstance(error, ImportError)
        self.assertIsNone(error.__cause__)
        self.assertTrue(error.__suppress_context__)
        self.assertEqual(m.llamadas_a_get_model, [])

    def test_un_paquete_instalado_que_no_se_deja_importar_no_se_da_por_ausente(self):
        """En Windows es corriente: el paquete está, y lo que falla es una DLL u otro paquete que él necesita."""
        casos = (("onnxruntime", ImportError("DLL load failed while importing onnxruntime_pybind11_state")),
                 ("insightface", ModuleNotFoundError("No module named 'cv2'", name="cv2")))
        real = builtins.__import__
        for paquete, fallo in casos:
            def importar(nombre, *a, paquete=paquete, fallo=fallo, **k):
                if nombre == paquete:
                    raise fallo
                return real(nombre, *a, **k)
            with self.subTest(paquete), carpeta_de_modelos() as carpeta, mundo():
                with mock.patch("builtins.__import__", importar), self.assertRaises(ErrorDelModelo) as e:
                    cargar(carpeta)
                self.assertEqual(str(e.exception), f"{paquete} está instalado, pero no se puede importar: {fallo}")

    def test_sin_onnxruntime(self):
        error, m = self._sin("onnxruntime")
        self.assertIn("falta onnxruntime: instálalo en el entorno de tu ComfyUI; Pupila no instala nada", str(error))
        self.assertNotIsInstance(error, ImportError)
        self.assertTrue(error.__suppress_context__)
        self.assertEqual(m.llamadas_a_get_model, [])


class G1_a_G7_La_huella(unittest.TestCase):
    def test_G1_dos_ficheros_con_su_huella_se_cargan_y_get_model_recibe_las_dos_rutas(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            r = cargar(carpeta)
            self.assertEqual([ruta for ruta, _ in m.llamadas_a_get_model], [str(carpeta / DET), str(carpeta / PUNTOS)])
        self.assertEqual(set(r), {"detector", "puntos", "entorno"})
        self.assertEqual(r["detector"].ruta, str(carpeta / DET))
        self.assertEqual(r["puntos"].ruta, str(carpeta / PUNTOS))

    def test_G2_un_byte_cambiado_en_el_detector_rechaza_con_todo_y_no_carga_nada(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cambiar_un_byte(carpeta / DET)
            hallada = huella_de((carpeta / DET).read_bytes())
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
            self.assertEqual(m.llamadas_a_get_model, [])
            self.assertEqual(m.eventos, [])
        texto = str(e.exception)
        self.assertTrue(texto.startswith("Pupila no carga el modelo: la huella de det_10g.onnx no coincide."))
        self.assertIn(str(carpeta / DET), texto)
        self.assertIn(f"({len(CONTENIDOS[DET])} bytes)".replace(f"{len(CONTENIDOS[DET])}", f"{len(CONTENIDOS[DET]):,}".replace(",", " ")), texto)
        self.assertIn("Esperada: " + tabla_de_serie()[DET], texto)
        self.assertIn("Hallada:  " + hallada, texto)
        self.assertIn("Pupila no descarga nada", texto)
        self.assertIn(str(carpeta / "huellas_propias.txt"), texto)

    def test_el_apartado_del_readme_que_cita_el_rechazo_existe_y_explica_las_huellas_propias(self):
        with carpeta_de_modelos() as carpeta, mundo():
            cambiar_un_byte(carpeta / DET)
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        citado = re.search(r"README, «([^»]+)»", str(e.exception)).group(1)
        apartados = dict(re.findall(r"(?ms)^## ([^\n]+)\n(.*?)(?=^## |\Z)", (_ruta.RAIZ / "README.md").read_text(encoding="utf-8")))
        self.assertIn(citado, apartados)
        self.assertIn("huellas_propias.txt", apartados[citado])

    def test_G3_un_byte_cambiado_en_los_106_puntos_tampoco_carga_el_detector(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cambiar_un_byte(carpeta / PUNTOS)
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
            self.assertEqual(m.llamadas_a_get_model, [])
            self.assertNotIn("carga det_10g.onnx", m.eventos)
        self.assertIn("la huella de 2d106det.onnx no coincide", str(e.exception))

    def test_G4_ausente_vacio_carpeta_y_sin_permiso_son_cuatro_mensajes_distintos(self):
        mensajes = {}
        with carpeta_de_modelos() as carpeta, mundo():
            (carpeta / DET).unlink()
            mensajes["ausente"] = self._error(carpeta)
        with carpeta_de_modelos() as carpeta, mundo():
            (carpeta / DET).write_bytes(b"")
            mensajes["vacío"] = self._error(carpeta)
        with carpeta_de_modelos() as carpeta, mundo():
            (carpeta / DET).unlink()
            (carpeta / DET).mkdir()
            mensajes["carpeta"] = self._error(carpeta)
        with carpeta_de_modelos() as carpeta, mundo():
            ruta = str(carpeta / DET)
            real = builtins.open

            def sin_permiso(fichero, *a, **k):
                if str(fichero) == ruta:
                    raise PermissionError(13, "Permission denied")
                return real(fichero, *a, **k)

            with mock.patch("builtins.open", sin_permiso):
                mensajes["sin permiso"] = self._error(carpeta)
        self.assertEqual(len(set(mensajes.values())), 4, mensajes)
        self.assertIn("falta", mensajes["ausente"])
        self.assertIn("vacío", mensajes["vacío"])
        self.assertIn("es una carpeta", mensajes["carpeta"])
        self.assertIn("permiso", mensajes["sin permiso"])
        for motivo, texto in mensajes.items():
            self.assertIn("det_10g.onnx", texto, motivo)

    def _error(self, carpeta):
        with self.assertRaises(ErrorDelModelo) as e:
            cargar(carpeta)
        return str(e.exception)

    def test_G5_la_huella_en_minusculas_vale_igual(self):
        with carpeta_de_modelos() as carpeta, mundo():
            minusculas = {nombre: huella.lower() for nombre, huella in tabla_de_serie().items()}
            r = cargar(carpeta, minusculas)
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)

    def test_G6_el_orden_es_huella_huella_telemetria_carga_carga(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            real = huellas.huella_de_fichero

            def apuntando(ruta):
                m.eventos.append(f"huella {os.path.basename(ruta)}")
                return real(ruta)

            with mock.patch.object(huellas, "huella_de_fichero", apuntando):
                cargar(carpeta)
        self.assertEqual(m.eventos, ["huella det_10g.onnx", "huella 2d106det.onnx", "telemetría",
                                     "carga det_10g.onnx", "carga 2d106det.onnx"])

    def test_G7_se_carga_el_fichero_comprobado_por_nombre_y_un_tercer_onnx_se_ignora(self):
        with carpeta_de_modelos(extra={"otro.onnx": b"no me cargues", "scrfd_10g_bnkps.onnx": b"tampoco"}) as carpeta, mundo() as m:
            cargar(carpeta)
        rutas = [ruta for ruta, _ in m.llamadas_a_get_model]
        self.assertEqual(rutas, [str(carpeta / DET), str(carpeta / PUNTOS)])

    def test_G7_get_model_no_recibe_download_ni_root(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cargar(carpeta)
        for _, kwargs in m.llamadas_a_get_model:
            self.assertEqual(list(kwargs), ["providers"])

    def test_si_get_model_falla_o_no_reconoce_el_fichero_es_error_del_modelo(self):
        with carpeta_de_modelos() as carpeta, mundo(get_model_da=None) as m:
            m.insightface.model_zoo.get_model = lambda ruta, **k: None
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        self.assertIn("no reconoce det_10g.onnx", str(e.exception))
        with carpeta_de_modelos() as carpeta, mundo() as m:
            def roto(ruta, **k):
                raise RuntimeError("fichero estropeado")
            m.insightface.model_zoo.get_model = roto
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        self.assertIn("fichero estropeado", str(e.exception))


class G8_Sin_cache(unittest.TestCase):
    def test_G8_dos_ejecuciones_leen_cada_fichero_dos_veces(self):
        with carpeta_de_modelos() as carpeta, mundo():
            cuentas = {DET: 0, PUNTOS: 0}
            real = builtins.open

            def contando(fichero, *a, **k):
                for nombre in cuentas:
                    if str(fichero) == str(carpeta / nombre):
                        cuentas[nombre] += 1
                return real(fichero, *a, **k)

            with mock.patch("builtins.open", contando):
                cargar(carpeta)
                cargar(carpeta)
        self.assertEqual(cuentas, {DET: 2, PUNTOS: 2})

    def test_G8_mismo_tamano_y_misma_fecha_con_otro_contenido_se_rechaza_en_la_segunda(self):
        with carpeta_de_modelos() as carpeta, mundo():
            ruta = carpeta / DET
            cargar(carpeta)
            antes = ruta.stat()
            datos = bytearray(ruta.read_bytes())
            datos[0] ^= 0xFF
            ruta.write_bytes(bytes(datos))
            os.utime(ruta, ns=(antes.st_atime_ns, antes.st_mtime_ns))
            despues = ruta.stat()
            self.assertEqual((despues.st_size, despues.st_mtime_ns), (antes.st_size, antes.st_mtime_ns))
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        self.assertIn("la huella de det_10g.onnx no coincide", str(e.exception))

    def test_la_huella_se_lee_en_trozos(self):
        with carpeta_de_modelos(contenidos={DET: b"x" * (3 << 20) + b"y", PUNTOS: b"z"}) as carpeta:
            huella, tamano = huellas.huella_de_fichero(str(carpeta / DET))
            self.assertEqual(tamano, (3 << 20) + 1)
            self.assertEqual(huella, huella_de(b"x" * (3 << 20) + b"y"))


class G9_G10_El_informe_del_caso_bueno_y_la_tabla(unittest.TestCase):
    def test_G9_las_cuatro_lineas_del_entorno_con_su_texto_exacto(self):
        with carpeta_de_modelos() as carpeta, mundo():
            r = cargar(carpeta)
        a, b = len(CONTENIDOS[DET]), len(CONTENIDOS[PUNTOS])
        self.assertEqual(r["entorno"], [
            "Entorno: insightface 0.7.3 · onnxruntime 1.22.0",
            "Proveedor: CPUExecutionProvider (pedido CPUExecutionProvider; usado CPUExecutionProvider en los dos modelos)",
            "Telemetría de onnxruntime: apagada (afecta a todo este ComfyUI)",
            (f"Modelo buffalo_l: det_10g.onnx ({huellas.formato_de_bytes(a)} bytes) huella correcta · "
             f"2d106det.onnx ({huellas.formato_de_bytes(b)} bytes) huella correcta")])

    def test_G9_los_tamanos_van_con_espacio_de_millares(self):
        self.assertEqual(huellas.formato_de_bytes(16923827), "16 923 827")
        self.assertEqual(huellas.formato_de_bytes(5030888), "5 030 888")
        self.assertEqual(huellas.formato_de_bytes(0), "0")
        self.assertEqual(huellas.formato_de_bytes(999), "999")

    def test_G9_el_nucleo_copia_esas_lineas_al_informe_sin_interpretarlas(self):
        from _fabrica import caras_del_ejemplo, detector_falso, imagen
        from pupila import nucleo
        from test_ensamblado import mandos
        with carpeta_de_modelos() as carpeta, mundo():
            entorno = cargar(carpeta)["entorno"]
        r = nucleo.procesar_lote([imagen()], detector_falso(caras_del_ejemplo()), mandos(), entorno)
        self.assertEqual(r["informe"].split("\n")[:4], entorno)

    def test_G10_la_tabla_de_serie_tiene_los_dos_ficheros_y_los_dos_son_64_hexadecimales(self):
        self.assertEqual(set(huellas.HUELLAS_DE_SERIE), {DET, PUNTOS})
        for nombre, huella in huellas.HUELLAS_DE_SERIE.items():
            with self.subTest(nombre=nombre):
                self.assertRegex(huella or "", r"\A[0-9A-F]{64}\Z")


class G11_a_G15_La_telemetria(unittest.TestCase):
    def test_G11_se_llama_una_vez_antes_de_crear_la_primera_sesion(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cargar(carpeta)
        self.assertEqual(m.eventos, ["telemetría", "carga det_10g.onnx", "carga 2d106det.onnx"])

    def test_G12_un_proceso_recien_nacido_no_da_la_telemetria_por_apagada(self):
        import importlib.util
        spec = importlib.util.spec_from_file_location("pupila.adaptador_nuevo", _ruta.SRC / "pupila" / "adaptador.py")
        nuevo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(nuevo)
        self.assertIs(nuevo._estado["telemetria_apagada"], False)
        with carpeta_de_modelos() as carpeta, mundo() as m:
            nuevo._olvidar_el_proceso()
            nuevo.cargar_modelos(str(carpeta), tabla_de_serie())
        self.assertEqual(m.eventos.count("telemetría"), 1)

    def test_G12_una_sola_llamada_aunque_se_carguen_dos_modelos_y_una_segunda_ejecucion_no_la_repite(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cargar(carpeta)
            cargar(carpeta)
        self.assertEqual(m.eventos.count("telemetría"), 1)
        self.assertEqual(m.eventos.count("carga det_10g.onnx"), 2)

    def test_G13_sin_la_funcion_se_niega_con_la_version_y_sin_crear_sesiones(self):
        with carpeta_de_modelos() as carpeta, mundo(con_telemetria=False, version_onnxruntime="1.19.2") as m, self.assertRaises(ErrorDelModelo) as e:
            cargar(carpeta)
        self.assertEqual(str(e.exception), "Pupila no carga el modelo: este `onnxruntime` (versión 1.19.2) no permite apagar su telemetría")
        self.assertEqual(m.eventos, [])

    def test_G14_si_la_funcion_lanza_una_excepcion_se_niega_y_sin_sesiones(self):
        with carpeta_de_modelos() as carpeta, mundo(telemetria_falla=True) as m:
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
            self.assertEqual(m.llamadas_a_get_model, [])
        self.assertIn("no permite apagar su telemetría", str(e.exception))
        self.assertIn("la telemetría no se deja", str(e.exception))

    def test_G14_tras_un_fallo_la_siguiente_ejecucion_lo_vuelve_a_intentar(self):
        with carpeta_de_modelos() as carpeta, mundo(telemetria_falla=True) as m:
            for _ in range(2):
                with self.assertRaises(ErrorDelModelo):
                    cargar(carpeta)
        self.assertEqual(m.eventos.count("telemetría"), 2)

    def test_G15_el_informe_dice_que_esta_apagada_y_que_afecta_a_todo_comfyui(self):
        with carpeta_de_modelos() as carpeta, mundo():
            r = cargar(carpeta)
        self.assertIn("Telemetría de onnxruntime: apagada (afecta a todo este ComfyUI)", r["entorno"])


class G16_a_G20_El_proveedor_y_las_versiones(unittest.TestCase):
    def test_G16_get_model_recibe_providers_con_solo_cpu(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            cargar(carpeta)
        for _, kwargs in m.llamadas_a_get_model:
            self.assertEqual(kwargs["providers"], ["CPUExecutionProvider"])

    def test_G17_sesiones_que_dicen_cpu_el_informe_dice_en_los_dos_modelos(self):
        with carpeta_de_modelos() as carpeta, mundo():
            r = cargar(carpeta)
        self.assertIn("usado CPUExecutionProvider en los dos modelos", r["entorno"][1])
        self.assertFalse([l for l in r["entorno"] if l.startswith("ATENCIÓN")])

    def test_G18_una_sesion_que_dice_cuda_da_atencion_con_el_modelo_y_no_detiene(self):
        for nombre, quien in ((DET, "el detector"), (PUNTOS, "el modelo de 106 puntos")):
            with self.subTest(nombre=nombre):
                with carpeta_de_modelos() as carpeta, mundo(proveedores_por_fichero={nombre: ["CUDAExecutionProvider", "CPUExecutionProvider"]}):
                    r = cargar(carpeta)
                self.assertIn(f"ATENCIÓN: se pidió CPUExecutionProvider y {quien} usa CUDAExecutionProvider", r["entorno"])
                self.assertIn("usado", "\n".join(r["entorno"]))
                self.assertTrue(r["detector"] is not None and r["puntos"] is not None)

    def test_G18_las_dos_en_cuda_dan_dos_atenciones(self):
        both = {DET: ["CUDAExecutionProvider"], PUNTOS: ["CUDAExecutionProvider"]}
        with carpeta_de_modelos() as carpeta, mundo(proveedores_por_fichero=both):
            r = cargar(carpeta)
        self.assertEqual(len([l for l in r["entorno"] if l.startswith("ATENCIÓN")]), 2)
        self.assertIn("usado CUDAExecutionProvider en los dos modelos", r["entorno"][1])

    def test_G18_si_cada_modelo_usa_uno_distinto_la_linea_lo_dice(self):
        with carpeta_de_modelos() as carpeta, mundo(proveedores_por_fichero={DET: ["CUDAExecutionProvider"]}):
            r = cargar(carpeta)
        self.assertIn("usado CUDAExecutionProvider en el detector y CPUExecutionProvider en el modelo de 106 puntos", r["entorno"][1])

    def test_G19_los_proveedores_disponibles_se_listan(self):
        with carpeta_de_modelos() as carpeta, mundo(disponibles=("CUDAExecutionProvider", "CPUExecutionProvider")):
            r = cargar(carpeta)
        self.assertIn("disponibles: CUDAExecutionProvider, CPUExecutionProvider", r["entorno"][1])

    def test_G19_si_solo_hay_uno_no_se_repite_en_la_linea(self):
        with carpeta_de_modelos() as carpeta, mundo(disponibles=("CPUExecutionProvider",)):
            r = cargar(carpeta)
        self.assertNotIn("disponibles", r["entorno"][1])

    def test_G20_version_no_probada_de_insightface(self):
        with carpeta_de_modelos() as carpeta, mundo(version_insightface="2.1"):
            r = cargar(carpeta)
        self.assertEqual(r["entorno"][0], "Entorno: insightface 2.1 versión no probada (probada: 0.7.3) · onnxruntime 1.22.0")

    def test_G20_version_no_probada_de_onnxruntime(self):
        with carpeta_de_modelos() as carpeta, mundo(version_onnxruntime="1.32.0"):
            r = cargar(carpeta)
        self.assertEqual(r["entorno"][0], "Entorno: insightface 0.7.3 · onnxruntime 1.32.0 versión no probada (probada: 1.22.0)")

    def test_G20_no_detiene_la_carga(self):
        with carpeta_de_modelos() as carpeta, mundo(version_insightface="2.1", version_onnxruntime="9.9"):
            r = cargar(carpeta)
        self.assertIsNotNone(r["detector"])


class _FinderQueApunta(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Hace de `insightface`: al importarse apunta el valor que tiene la variable en ese instante."""

    def __init__(self, nombre, anotado):
        self.nombre, self.anotado = nombre, anotado

    def find_spec(self, fullname, path, target=None):
        if fullname == self.nombre:
            return importlib.machinery.ModuleSpec(fullname, self)
        return None

    def create_module(self, spec):
        return None

    def exec_module(self, modulo):
        self.anotado.append(os.environ.get(adaptador.VARIABLE_DE_ALBUMENTATIONS))
        modulo.__version__ = "0.7.3"
        modulo.model_zoo = types.SimpleNamespace(get_model=lambda ruta, **k: types.SimpleNamespace(
            ruta=ruta, session=types.SimpleNamespace(get_providers=lambda: ["CPUExecutionProvider"])))


class G21_a_G24_La_variable_de_albumentations(unittest.TestCase):
    def _cargar_con_finder(self, previa=None, albumentations_cargada=False):
        anotado = []
        with carpeta_de_modelos() as carpeta, mundo():
            sys.modules.pop("insightface")                      # que se importe de verdad, por el finder
            finder = _FinderQueApunta("insightface", anotado)
            sys.meta_path.insert(0, finder)
            try:
                if previa is not None:
                    os.environ[adaptador.VARIABLE_DE_ALBUMENTATIONS] = previa
                if albumentations_cargada:
                    sys.modules["albumentations"] = types.ModuleType("albumentations")
                r = cargar(carpeta)
            finally:
                sys.meta_path.remove(finder)
                sys.modules.pop("insightface", None)
        return anotado, r

    def test_G21_en_el_instante_de_importar_insightface_vale_1(self):
        anotado, r = self._cargar_con_finder()
        self.assertEqual(anotado, ["1"])
        self.assertFalse([l for l in r["entorno"] if "NO_ALBUMENTATIONS_UPDATE" in l])  # el caso bueno no dice nada

    def test_G21_la_pone_antes_de_importar_y_no_antes_de_cargar_el_modulo(self):
        import importlib
        with carpeta_de_modelos(), mundo():
            self.assertNotIn(adaptador.VARIABLE_DE_ALBUMENTATIONS, os.environ)
            importlib.reload(adaptador)                          # importar el adaptador no la pone
            self.assertNotIn(adaptador.VARIABLE_DE_ALBUMENTATIONS, os.environ)

    def test_G22_si_el_usuario_la_tenia_en_0_se_respeta_y_el_informe_lo_dice(self):
        anotado, r = self._cargar_con_finder(previa="0")
        self.assertEqual(anotado, ["0"])
        self.assertIn("Variable NO_ALBUMENTATIONS_UPDATE: definida por ti: 0; la consulta puede ocurrir", r["entorno"])

    def test_G22_si_el_usuario_la_tenia_en_1_no_hay_nada_que_decir(self):
        anotado, r = self._cargar_con_finder(previa="1")
        self.assertEqual(anotado, ["1"])
        self.assertFalse([l for l in r["entorno"] if "NO_ALBUMENTATIONS_UPDATE" in l])

    def test_G23_albumentations_ya_cargada_el_informe_dice_que_la_variable_llega_tarde(self):
        _, r = self._cargar_con_finder(albumentations_cargada=True)
        self.assertTrue([l for l in r["entorno"] if "llega tarde" in l and "albumentations" in l], r["entorno"])

    def test_G24_importar_el_adaptador_no_importa_insightface_onnxruntime_ni_albumentations(self):
        codigo = ("import sys; sys.path.insert(0, sys.argv[1]); import pupila.adaptador, pupila.huellas; "
                  "print([m for m in ('insightface', 'onnxruntime', 'albumentations') if m in sys.modules])")
        salida = subprocess.run([sys.executable, "-I", "-c", codigo, str(_ruta.SRC)], capture_output=True, text=True, check=True)
        self.assertEqual(salida.stdout.strip(), "[]")

    def test_G24_ni_llamar_a_las_funciones_que_no_cargan_los_importa(self):
        codigo = ("import sys; sys.path.insert(0, sys.argv[1]); from pupila import adaptador, huellas; "
                  "adaptador.preparar_variable_de_albumentations(); huellas.leer_huellas_propias('x'); "
                  "print([m for m in ('insightface', 'onnxruntime', 'albumentations') if m in sys.modules])")
        salida = subprocess.run([sys.executable, "-I", "-c", codigo, str(_ruta.SRC)], capture_output=True, text=True, check=True)
        self.assertEqual(salida.stdout.strip(), "[]")


RAIZ = _ruta.RAIZ


class L4_Un_nodo_a_la_vez(unittest.TestCase):
    def test_el_README_tambien_lo_dice(self):
        texto = (RAIZ / "README.md").read_text(encoding="utf-8")
        self.assertIn("los nodos se ejecutan de uno en uno", texto)

    def test_el_codigo_lo_dice_junto_a_la_cache(self):
        fuente = (RAIZ / "src" / "pupila" / "adaptador.py").read_text(encoding="utf-8")
        i = fuente.index("_estado = {")
        self.assertIn("un nodo a la vez", fuente[max(0, i - 800): i + 800])

    def test_la_cache_guarda_una_sola_entrada(self):
        with carpeta_de_modelos() as una, carpeta_de_modelos() as otra, mundo():
            adaptador._olvidar_el_proceso()
            adaptador.obtener_modelos(str(una), tabla_de_serie())
            adaptador.obtener_modelos(str(otra), tabla_de_serie())
            self.assertEqual(adaptador._estado["sesiones"]["clave"][0], str(otra))


HUELLA_DET = "5838F7FE053675B1C7A08B633DF49E7AF5495CEE0493C7DCF6697200B85B5B91"


HUELLA_PUNTOS = "F001B856447C413801EF5C42091ED0CD516FCD21F2D6B79635B1E733A7109DBF"


class I1_Las_huellas_de_serie(unittest.TestCase):
    def test_las_dos_huellas_de_serie_no_han_cambiado(self):
        self.assertEqual(huellas.HUELLAS_DE_SERIE, {DET: HUELLA_DET, PUNTOS: HUELLA_PUNTOS})

    def test_ninguna_huella_de_serie_falta(self):
        for nombre, huella in huellas.HUELLAS_DE_SERIE.items():
            with self.subTest(nombre=nombre):
                self.assertIsNotNone(huella)
                self.assertRegex(huella, r"\A[0-9A-F]{64}\Z")


def _todas_las_lineas_del_entorno():
    """Una carga en la que sale CADA línea posible del entorno, y la lista de lo que salió."""
    with carpeta_de_modelos() as carpeta:
        (carpeta / "huellas_propias.txt").write_text(
            f"{DET} {huella_de(CONTENIDOS[DET])}\n{PUNTOS} {huella_de(CONTENIDOS[PUNTOS])}\nsolo-un-campo\n", encoding="utf-8")
        serie = {DET: None, PUNTOS: None}
        with mundo(version_insightface="2.1", disponibles=("CUDAExecutionProvider", "CPUExecutionProvider"),
                   proveedores_por_fichero={DET: ["DmlExecutionProvider", "CPUExecutionProvider"],
                                            PUNTOS: ["CUDAExecutionProvider", "CPUExecutionProvider"]}):
            os.environ[adaptador.VARIABLE_DE_ALBUMENTATIONS] = "0"
            sys.modules["albumentations"] = types.ModuleType("albumentations")
            return adaptador.cargar_modelos(str(carpeta), serie)["entorno"]


def _lo_que_ve_el_usuario():
    """Todo el texto que el adaptador puede dar, juntado: las líneas del entorno y los mensajes de error, sacados de verdad."""
    textos = list(_todas_las_lineas_del_entorno())
    with carpeta_de_modelos() as carpeta, mundo():                     # una línea; todas cuentan
        (carpeta / "huellas_propias.txt").write_text(f"{DET} {huella_de(CONTENIDOS[DET])}\n", encoding="utf-8")
        textos += adaptador.cargar_modelos(str(carpeta), tabla_de_serie())["entorno"]
    with carpeta_de_modelos() as carpeta, mundo():                     # el tope de 100 líneas
        (carpeta / "huellas_propias.txt").write_text("# c\n" * 101, encoding="utf-8")
        textos += adaptador.cargar_modelos(str(carpeta), tabla_de_serie())["entorno"]
    with carpeta_de_modelos() as carpeta, mundo():                     # no se pudo leer
        (carpeta / "huellas_propias.txt").mkdir()
        textos += adaptador.cargar_modelos(str(carpeta), tabla_de_serie())["entorno"]
    with carpeta_de_modelos() as carpeta:                              # los cuatro mensajes de un fichero que no vale
        (carpeta / DET).unlink()
        (carpeta / PUNTOS).write_bytes(b"")
        (carpeta / "otra").mkdir()
        for fallo in (lambda: huellas.examinar_fichero(str(carpeta), DET), lambda: huellas.examinar_fichero(str(carpeta), PUNTOS),
                      lambda: huellas.examinar_fichero(str(carpeta), "otra")):
            try:
                fallo()
            except huellas.ErrorDelModelo as error:
                textos.append(str(error))
        (carpeta / PUNTOS).write_bytes(b"x")
        with unittest.mock.patch.object(huellas, "huella_de_fichero", side_effect=PermissionError):
            try:
                huellas.examinar_fichero(str(carpeta), PUNTOS)
            except huellas.ErrorDelModelo as error:
                textos.append(str(error))
    return "\n".join(textos)


# Todas las líneas que puede llevar el entorno, en su orden. Lo que va entre `<…>` cambia; el resto es literal.
LINEAS_DEL_ENTORNO = [
    "Entorno: insightface <versión> · onnxruntime <versión>",
    "Variable NO_ALBUMENTATIONS_UPDATE: definida por ti: <valor>; la consulta puede ocurrir",
    "Variable NO_ALBUMENTATIONS_UPDATE: llega tarde, `albumentations` ya estaba cargada (otro nodo importó `insightface` antes); la consulta puede haber ocurrido",
    "Proveedor: <…>",
    "ATENCIÓN: se pidió CPUExecutionProvider y el detector usa <proveedor>",
    "ATENCIÓN: se pidió CPUExecutionProvider y el modelo de 106 puntos usa <proveedor>",
    "Telemetría de onnxruntime: apagada (afecta a todo este ComfyUI)",
    "Huellas propias: <…>",
    "Modelo buffalo_l: <…>",
    "ATENCIÓN: la huella de det_10g.onnx no es la de serie",
    "ATENCIÓN: la huella de 2d106det.onnx no es la de serie",
]


# Trozos fijos de lo que el adaptador le dice al usuario, en las líneas del entorno o en sus errores.
FRAGMENTOS = [
    "Pupila no carga el modelo: falta ",
    "pon tú ahí ese fichero",
    " es una carpeta y tendría que ser el fichero ",
    " está vacío (0 bytes)",
    "no hay permiso para leer ",
    "distinto en cada modelo",
    "; disponibles: ",
    "versión no probada (probada: ",
    "ATENCIÓN: se pidió CPUExecutionProvider y",
    "el detector",
    "el modelo de 106 puntos",
    "definida por ti",
    "la consulta puede ocurrir",
    "llega tarde",
    "la consulta puede haber ocurrido",
    "todas cuentan",
    "Solo se leen las 100 primeras líneas; el fichero tiene",
    "Huellas propias: no se pudo leer (",
    "1 línea leída",
]


class I2_Los_textos_del_adaptador(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lo_que_se_ve = _lo_que_ve_el_usuario()

    def test_las_lineas_del_entorno_salen_todas_y_en_su_orden(self):
        reales = _todas_las_lineas_del_entorno()
        self.assertEqual(len(reales), len(LINEAS_DEL_ENTORNO))
        for numero, (plantilla, real) in enumerate(zip(LINEAS_DEL_ENTORNO, reales), start=1):
            with self.subTest(linea=numero):
                self.assertTrue(repo.encaja_con_plantilla(plantilla, real), f"\n  esperada: {plantilla}\n  dada:     {real}")

    def test_en_el_caso_bueno_solo_salen_cuatro_lineas(self):
        with carpeta_de_modelos() as carpeta, mundo():
            self.assertEqual(len(adaptador.cargar_modelos(str(carpeta), tabla_de_serie())["entorno"]), 4)

    def test_cada_texto_fijo_lo_da_el_codigo(self):
        for fragmento in FRAGMENTOS:
            with self.subTest(fragmento=fragmento):
                self.assertTrue(fragmento in self.lo_que_se_ve, f"el código no da nunca «{fragmento}»")

    def test_las_plantillas_distinguen_una_linea_cambiada(self):
        self.assertTrue(repo.encaja_con_plantilla("Telemetría: <…>", "Telemetría: apagada"))
        self.assertFalse(repo.encaja_con_plantilla("Telemetría: <…>", "Telemetria: apagada"))
        self.assertFalse(repo.encaja_con_plantilla("Modelo <…> fin", "Modelo x fin y"))
        self.assertFalse(repo.encaja_con_plantilla("A.B", "AxB"))


if __name__ == "__main__":
    unittest.main()
