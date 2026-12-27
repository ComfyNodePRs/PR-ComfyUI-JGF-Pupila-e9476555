# SPDX-License-Identifier: GPL-3.0-or-later
"""K1 a K8: la capa de ComfyUI (el nodo), con `torch`, `folder_paths`, `insightface` y `onnxruntime` falsos.

K1 · el nodo tal como lo ve el usuario (entradas, salidas, nombre) y sus tablas del README   K2 · de IMAGE a imágenes del núcleo
K3 · de las ventanas del núcleo a MASK                    K4 · `ejecutar`: el orden, los errores sin envolver
K5 · el nodo entero, de punta a punta                     K6 · el paquete tal como lo carga ComfyUI
"""
import importlib
import importlib.util
import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import _repositorio as repo
import _ruta
from _fabrica import cara_cruda, caras_del_ejemplo, detector_falso, ojo_crudo
from _modelo_falso import CONTENIDOS, mundo, puntos_de_una_cara, tabla_de_serie
from _numpy_falso import TensorFalso, folder_paths_falso, imagen_falsa, torch_falso
from pupila import huellas, nodo, nucleo
from pupila.huellas import ErrorDelModelo

RAIZ = _ruta.RAIZ
README = RAIZ / "README.md"
MANDOS = dict(margen=0.0, suavizado=0.2, ojo_minimo=12, umbral=0.5, ojos_dudosos=False, busqueda=False)


def _tabla_de_markdown(texto, primera_celda):
    """Las filas `| a | b | c |` de la tabla de `texto` cuya cabecera empieza por `primera_celda`: lista de listas de celdas."""
    lineas = texto.split("\n")
    inicio = next(i for i, l in enumerate(lineas) if l.startswith("|") and l.strip("| ").startswith(primera_celda))
    filas = []
    for linea in lineas[inicio + 2:]:
        if not linea.startswith("|"):
            break
        filas.append([c.strip() for c in linea.strip().strip("|").split("|")])
    return filas


def _numero(texto):
    return float(texto.replace(",", "."))


class K1_El_nodo_visto_por_el_usuario(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.entradas = nodo.Pupila.INPUT_TYPES()
        cls.readme = README.read_text(encoding="utf-8")

    def test_las_siete_entradas_en_su_orden_y_ninguna_opcional(self):
        self.assertEqual(set(self.entradas), {"required"})
        self.assertEqual(list(self.entradas["required"]),
                         ["imagen", "margen", "suavizado", "ojo_minimo", "umbral", "ojos_dudosos", "busqueda"])

    def test_los_tipos_los_valores_de_partida_y_los_limites(self):
        e = self.entradas["required"]
        self.assertEqual(e["imagen"], ("IMAGE",))
        for nombre, partida in (("margen", 0.0), ("suavizado", 0.2), ("umbral", 0.5)):
            with self.subTest(nombre):
                self.assertEqual(e[nombre][0], "FLOAT")
                self.assertEqual((e[nombre][1]["default"], e[nombre][1]["min"], e[nombre][1]["max"]), (partida, 0.0, 1.0))
        self.assertEqual(e["ojo_minimo"][0], "INT")
        self.assertEqual((e["ojo_minimo"][1]["default"], e["ojo_minimo"][1]["min"]), (12, 0))
        for nombre in ("ojos_dudosos", "busqueda"):
            with self.subTest(nombre):
                self.assertEqual(e[nombre][0], "BOOLEAN")
                self.assertIs(e[nombre][1]["default"], False)

    def test_los_valores_de_partida_pasan_la_validacion_del_nucleo(self):
        partida = {n: v[1]["default"] for n, v in self.entradas["required"].items() if n != "imagen"}
        self.assertEqual(nucleo.validar_ajustes(partida)["umbral"], 0.5)

    def test_los_limites_del_nodo_son_los_de_validar_ajustes(self):
        e = self.entradas["required"]
        for nombre in ("margen", "suavizado", "umbral"):
            with self.subTest(nombre):
                nucleo.validar_ajustes(dict(MANDOS, **{nombre: e[nombre][1]["min"]}))
                nucleo.validar_ajustes(dict(MANDOS, **{nombre: e[nombre][1]["max"]}))
                with self.assertRaises(nucleo.ErrorDeEntrada):
                    nucleo.validar_ajustes(dict(MANDOS, **{nombre: e[nombre][1]["max"] + 0.01}))

    def test_la_tabla_de_entradas_del_README_dice_lo_mismo_que_el_nodo(self):
        filas = _tabla_de_markdown(self.readme, "Entrada")
        self.assertEqual([f[0].strip("`") for f in filas], list(self.entradas["required"]))
        for nombre, partida, limites, _que_hace in filas:
            nombre = nombre.strip("`")
            with self.subTest(nombre):
                real = self.entradas["required"][nombre]
                if nombre == "imagen":
                    self.assertEqual((partida, limites), ("—", "—"))
                    continue
                opciones = real[1]
                self.assertEqual(partida, "sí" if opciones["default"] is True else "no" if opciones["default"] is False
                                 else str(opciones["default"]).replace(".", ","))
                if "min" in opciones:
                    minimo, maximo = limites.split(" a ")
                    self.assertEqual((_numero(minimo), _numero(maximo)), (opciones["min"], opciones["max"]))
                else:
                    self.assertEqual(limites, "—")

    def test_las_seis_salidas_y_sus_tipos(self):
        self.assertEqual(nodo.Pupila.RETURN_NAMES,
                         ("mascaras_por_cara", "mascara_por_imagen", "informe", "datos", "n_caras", "n_ojos"))
        self.assertEqual(nodo.Pupila.RETURN_TYPES, ("MASK", "MASK", "STRING", "STRING", "INT", "INT"))

    def test_la_tabla_de_salidas_del_README_dice_lo_mismo_que_el_nodo(self):
        filas = _tabla_de_markdown(self.readme, "Salida")
        self.assertEqual([f[0].strip("`") for f in filas], list(nodo.Pupila.RETURN_NAMES))
        self.assertEqual([f[1].split()[0] for f in filas], list(nodo.Pupila.RETURN_TYPES))

    def test_nombre_categoria_y_funcion(self):
        self.assertEqual(nodo.NODE_CLASS_MAPPINGS, {"Pupila": nodo.Pupila})
        self.assertEqual(nodo.NODE_DISPLAY_NAME_MAPPINGS, {"Pupila": "Pupila"})
        self.assertEqual(nodo.Pupila.CATEGORY, "Pupila")
        self.assertTrue(callable(getattr(nodo.Pupila, nodo.Pupila.FUNCTION)))
        self.assertEqual(len(nodo.Pupila.RETURN_NAMES), len(nodo.Pupila.RETURN_TYPES))

    def test_la_funcion_del_nodo_recibe_las_entradas_por_su_nombre(self):
        import inspect
        parametros = list(inspect.signature(nodo.Pupila.detectar).parameters)
        self.assertEqual(parametros, ["self", *self.entradas["required"]])

    def test_el_README_dice_el_nombre_y_la_categoria(self):
        self.assertIn("el nodo `Pupila`, que está en la categoría del mismo nombre", self.readme)


class K2_De_IMAGE_a_imagenes_del_nucleo(unittest.TestCase):
    def test_cada_imagen_del_lote_es_una_imagen_con_su_tamano_y_sus_pixeles(self):
        lote = imagen_falsa(lote=2, alto=4, ancho=5)
        r = nodo.a_imagenes(lote)
        self.assertEqual([(i["ancho"], i["alto"]) for i in r], [(5, 4), (5, 4)])
        self.assertEqual(len(r), 2)
        self.assertEqual(r[1]["pixeles"].shape, (4, 5, 3))
        self.assertTrue(all(type(i["ancho"]) is int and type(i["alto"]) is int for i in r))

    def test_cada_imagen_lleva_sus_propios_pixeles(self):
        lote = imagen_falsa(lote=3, alto=2, ancho=2, valor=lambda b, y, x, c: float(b))
        self.assertEqual([i["pixeles"].tolist()[0][0][0] for i in nodo.a_imagenes(lote)], [0.0, 1.0, 2.0])

    def test_cuatro_canales_valen(self):
        self.assertEqual(len(nodo.a_imagenes(imagen_falsa(canales=4))), 1)

    def test_un_lote_vacio_son_cero_imagenes(self):
        self.assertEqual(nodo.a_imagenes(imagen_falsa(lote=0, alto=4, ancho=5)), [])

    def test_lo_que_no_es_un_lote_de_imagenes_es_un_error_de_entrada_que_dice_la_forma(self):
        for malo, forma in ((TensorFalso([[[0.0, 0.0]]]), "1 × 1 × 2"), (TensorFalso([[0.0]]), "1 × 1"),
                            (imagen_falsa(canales=2), "1 × 4 × 5 × 2"), (imagen_falsa(canales=1), "1 × 4 × 5 × 1")):
            with self.subTest(forma):
                with self.assertRaises(nucleo.ErrorDeEntrada) as e:
                    nodo.a_imagenes(malo)
                self.assertIn(forma, str(e.exception))
                self.assertIn("imagen", str(e.exception))


class K3_De_las_ventanas_a_MASK(unittest.TestCase):
    def setUp(self):
        self.torch = torch_falso()

    def _resultado(self, por_cara, por_imagen):
        return {"mascaras_por_cara": por_cara, "mascara_por_imagen": por_imagen}

    def test_cada_ventana_va_a_su_sitio_y_el_resto_es_cero(self):
        ventana = {"x": 2, "y": 1, "ancho": 3, "alto": 2, "filas": [[0.5, 1.0, 0.25], [0.0, 0.75, 1.0]]}
        m = nodo.a_mascaras(self.torch, [{"imagen": 1, "cara": 1, "ventana": ventana}], 4, 6)
        self.assertEqual(m.shape, (1, 4, 6))
        self.assertEqual(m.tolist()[0], [[0.0] * 6, [0.0, 0.0, 0.5, 1.0, 0.25, 0.0], [0.0, 0.0, 0.0, 0.75, 1.0, 0.0], [0.0] * 6])

    def test_una_mascara_por_entrada_y_en_su_orden(self):
        a = {"x": 0, "y": 0, "ancho": 1, "alto": 1, "filas": [[1.0]]}
        b = {"x": 1, "y": 1, "ancho": 1, "alto": 1, "filas": [[0.5]]}
        m = nodo.a_mascaras(self.torch, [{"imagen": 1, "cara": 1, "ventana": a}, {"imagen": 1, "cara": 2, "ventana": b}], 2, 2)
        self.assertEqual(m.tolist(), [[[1.0, 0.0], [0.0, 0.0]], [[0.0, 0.0], [0.0, 0.5]]])

    def test_una_entrada_sin_ventana_es_una_mascara_de_ceros(self):
        m = nodo.a_mascaras(self.torch, [{"imagen": 1, "cara": 0, "ventana": None}], 3, 2)
        self.assertEqual(m.shape, (1, 3, 2))
        self.assertEqual(m.tolist(), [[[0.0, 0.0]] * 3])

    def test_la_ventana_que_llega_al_borde_cabe(self):
        v = {"x": 4, "y": 3, "ancho": 2, "alto": 1, "filas": [[1.0, 1.0]]}
        m = nodo.a_mascaras(self.torch, [{"imagen": 1, "ventana": v}], 4, 6)
        self.assertEqual(m.tolist()[0][3], [0.0, 0.0, 0.0, 0.0, 1.0, 1.0])

    def test_los_tensores_son_de_32_bits(self):
        m = nodo.a_mascaras(self.torch, [{"imagen": 1, "ventana": None}], 2, 2)
        self.assertEqual(m.dtype, "float32")

    def test_sin_entradas_no_hay_mascaras_pero_si_el_tamano(self):
        self.assertEqual(nodo.a_mascaras(self.torch, [], 3, 2).shape, (0, 3, 2))


class K4_Ejecutar(unittest.TestCase):
    def setUp(self):
        self.torch = torch_falso()
        self.lote = imagen_falsa(lote=1, alto=140, ancho=200)
        self.llamadas = []

    def _preparar(self, caras=None, entorno=("Entorno: de prueba",), error=None):
        caras = caras_del_ejemplo() if caras is None else caras

        def preparar():
            self.llamadas.append("preparar")
            if error is not None:
                raise error
            return detector_falso(caras), list(entorno)
        return preparar

    def test_devuelve_las_seis_salidas_con_sus_tipos(self):
        caras = [cara_cruda(recuadro=(40, 20, 160, 130), puntuacion=0.9, ojos=[ojo_crudo(76, 64, 24), ojo_crudo(124, 64, 24)])]
        r = nodo.ejecutar(self.lote, MANDOS, self._preparar(caras), self.torch)
        por_cara, por_imagen, informe, datos, n_caras, n_ojos = r
        self.assertEqual((por_cara.shape, por_imagen.shape), ((1, 140, 200), (1, 140, 200)))
        self.assertTrue(informe.startswith("Entorno: de prueba\nImagen 1 (200 × 140): 1 cara"))
        self.assertEqual(json.loads(datos)["imagenes"][0]["caras"][0]["numero"], 1)
        self.assertEqual((n_caras, n_ojos), (1, 2))
        self.assertTrue(type(n_caras) is int and type(n_ojos) is int)
        self.assertGreater(sum(sum(f) for f in por_cara.tolist()[0]), 0)

    def test_una_mascara_por_cara_con_ojos_y_una_por_imagen(self):
        two = [cara_cruda(recuadro=(10, 10, 90, 100), ojos=[ojo_crudo(30, 50, 20), ojo_crudo(70, 50, 20)]),
               cara_cruda(recuadro=(110, 10, 190, 100), ojos=[ojo_crudo(130, 50, 24), ojo_crudo(170, 50, 24)])]
        r = nodo.ejecutar(self.lote, MANDOS, self._preparar(two), self.torch)
        self.assertEqual(r[4], 2)
        self.assertEqual(r[0].shape[0], 2)
        self.assertEqual(r[1].shape[0], 1)

    def test_sin_caras_hay_una_mascara_de_ceros_por_cara_y_una_por_imagen(self):
        r = nodo.ejecutar(self.lote, MANDOS, self._preparar([]), self.torch)
        self.assertEqual((r[0].shape, r[1].shape, r[4], r[5]), ((1, 140, 200), (1, 140, 200), 0, 0))
        self.assertEqual(sum(sum(f) for f in r[0].tolist()[0]), 0)

    def test_un_lote_vacio_no_se_cae_y_da_la_mascara_de_ceros_de_las_caras(self):
        r = nodo.ejecutar(imagen_falsa(lote=0, alto=140, ancho=200), MANDOS, self._preparar([]), self.torch)
        self.assertEqual((r[0].shape, r[1].shape), ((1, 140, 200), (0, 140, 200)))
        self.assertIn("Sin imágenes.", r[2])
        self.assertEqual((r[4], r[5]), (0, 0))

    def test_dos_imagenes_dan_dos_mascaras_por_imagen(self):
        r = nodo.ejecutar(imagen_falsa(lote=2, alto=140, ancho=200), MANDOS, self._preparar([]), self.torch)
        self.assertEqual(r[1].shape, (2, 140, 200))

    def test_un_mando_malo_se_dice_antes_de_cargar_nada(self):
        for malo in (dict(MANDOS, margen=1.5), dict(MANDOS, busqueda=1), {"margen": 0.0}):
            with self.subTest(malo=str(malo)[:40]):
                self.llamadas.clear()
                with self.assertRaises(nucleo.ErrorDeEntrada):
                    nodo.ejecutar(self.lote, malo, self._preparar(), self.torch)
                self.assertEqual(self.llamadas, [])

    def test_una_imagen_que_no_vale_se_dice_antes_de_cargar_nada(self):
        with self.assertRaises(nucleo.ErrorDeEntrada):
            nodo.ejecutar(imagen_falsa(canales=1), MANDOS, self._preparar(), self.torch)
        self.assertEqual(self.llamadas, [])

    def test_el_error_del_modelo_sube_el_mismo_y_con_su_mensaje_tal_cual(self):
        error = ErrorDelModelo("Pupila no carga el modelo: la huella de det_10g.onnx no coincide.\n  Fichero: x")
        with self.assertRaises(ErrorDelModelo) as e:
            nodo.ejecutar(self.lote, MANDOS, self._preparar(error=error), self.torch)
        self.assertIs(e.exception, error)
        self.assertEqual(str(e.exception), "Pupila no carga el modelo: la huella de det_10g.onnx no coincide.\n  Fichero: x")

    def test_un_dato_invalido_del_detector_sube_como_error_del_detector_con_el_numero_de_imagen(self):
        mala = cara_cruda(recuadro=(160, 20, 40, 130))
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nodo.ejecutar(self.lote, MANDOS, self._preparar([mala]), self.torch)
        self.assertTrue(str(e.exception).startswith("imagen 1: el detector devolvió datos inválidos"))

    def test_un_error_imprevisto_sube_tal_cual(self):
        with self.assertRaises(ZeroDivisionError):
            nodo.ejecutar(self.lote, MANDOS, self._preparar(error=ZeroDivisionError("raro")), self.torch)

    def test_lo_que_recibe_el_nucleo_son_las_siete_cosas_en_su_sitio(self):
        visto = {}

        def espia(imagenes, detector, ajustes_, entorno):
            visto.update(imagenes=imagenes, ajustes=ajustes_, entorno=entorno)
            return {"mascaras_por_cara": [], "mascara_por_imagen": [], "informe": "i", "datos": "{}", "n_caras": 0, "n_ojos": 0}

        with mock.patch.object(nucleo, "procesar_lote", espia):
            nodo.ejecutar(self.lote, MANDOS, self._preparar(entorno=("a", "b")), self.torch)
        self.assertEqual(visto["entorno"], ["a", "b"])
        self.assertEqual(visto["ajustes"], MANDOS)
        self.assertEqual(len(visto["imagenes"]), 1)


class K5_El_nodo_entero(unittest.TestCase):
    """`Pupila().detectar(...)` con todo lo de fuera falso: `torch`, `folder_paths`, `onnxruntime`, `insightface` y los ficheros."""

    def _escenario(self, raiz, **kw):
        carpeta = Path(raiz) / "insightface" / "models" / "buffalo_l"
        carpeta.mkdir(parents=True)
        for nombre, datos in CONTENIDOS.items():
            (carpeta / nombre).write_bytes(datos)
        m = mundo(detecciones=lambda img, t: [[40, 20, 160, 130, 0.97]],
                  puntos=lambda img, face: puntos_de_una_cara(tuple(face.bbox)), **kw)
        return carpeta, m

    def _con_todo_falso(self, raiz, m):
        piezas = {"torch": torch_falso(), "folder_paths": folder_paths_falso(raiz)}
        return mock.patch.dict(sys.modules, piezas), mock.patch.dict(huellas.HUELLAS_DE_SERIE, tabla_de_serie())

    def test_el_nodo_lee_la_carpeta_models_insightface_models_buffalo_l(self):
        with tempfile.TemporaryDirectory() as raiz:
            self.assertEqual(nodo.carpeta_del_modelo(folder_paths_falso(raiz)),
                             os.path.join(raiz, "insightface", "models", "buffalo_l"))

    def test_de_punta_a_punta(self):
        with tempfile.TemporaryDirectory() as raiz:
            _, contexto = self._escenario(raiz)
            with contexto as m:
                a, b = self._con_todo_falso(raiz, m)
                with a, b:
                    salidas = nodo.Pupila().detectar(imagen_falsa(1, 140, 200), **MANDOS)
        por_cara, por_imagen, informe, datos, n_caras, n_ojos = salidas
        self.assertEqual((por_cara.shape, por_imagen.shape), ((1, 140, 200), (1, 140, 200)))
        self.assertEqual((n_caras, n_ojos), (1, 2))
        lineas = informe.split("\n")
        self.assertEqual(lineas[0], "Entorno: insightface 0.7.3 · onnxruntime 1.22.0")
        self.assertTrue(lineas[3].startswith("Modelo buffalo_l: det_10g.onnx"))
        self.assertTrue(lineas[4].startswith("Imagen 1 (200 × 140): 1 cara"))
        self.assertEqual(json.loads(datos)["imagenes"][0]["caras"][0]["numero"], 1)
        plano = por_cara.tolist()[0]
        self.assertEqual(plano[0][0], 0.0)
        self.assertGreater(plano[64][76], 0.5)                        # el centro de un ojo
        self.assertGreater(plano[64][124], 0.5)                       # el del otro

    def test_la_segunda_ejecucion_reutiliza_las_sesiones_y_el_informe_lleva_el_mismo_entorno(self):
        with tempfile.TemporaryDirectory() as raiz:
            _, contexto = self._escenario(raiz)
            with contexto as m:
                a, b = self._con_todo_falso(raiz, m)
                with a, b:
                    primera = nodo.Pupila().detectar(imagen_falsa(1, 140, 200), **MANDOS)
                    segunda = nodo.Pupila().detectar(imagen_falsa(1, 140, 200), **MANDOS)
        self.assertEqual(len(m.llamadas_a_get_model), 2)
        self.assertEqual(primera[2], segunda[2])

    def test_un_fichero_que_no_es_el_de_serie_para_el_nodo_con_el_mensaje_del_adaptador_tal_cual(self):
        with tempfile.TemporaryDirectory() as raiz:
            carpeta, contexto = self._escenario(raiz)
            (carpeta / "det_10g.onnx").write_bytes(b"cambiado")
            with contexto as m:
                a, b = self._con_todo_falso(raiz, m)
                with a, b, self.assertRaises(ErrorDelModelo) as e:
                    nodo.Pupila().detectar(imagen_falsa(1, 140, 200), **MANDOS)
        self.assertTrue(str(e.exception).startswith("Pupila no carga el modelo: la huella de det_10g.onnx no coincide."))
        self.assertEqual(m.llamadas_a_get_model, [])

    def test_un_mando_malo_no_toca_los_ficheros_del_modelo(self):
        with tempfile.TemporaryDirectory() as raiz:
            _, contexto = self._escenario(raiz)
            with contexto as m:
                a, b = self._con_todo_falso(raiz, m)
                with a, b, mock.patch.object(huellas, "huella_de_fichero") as huella, self.assertRaises(nucleo.ErrorDeEntrada):
                    nodo.Pupila().detectar(imagen_falsa(1, 140, 200), **dict(MANDOS, umbral=7.0))
        huella.assert_not_called()


class K6_El_paquete_tal_como_lo_carga_ComfyUI(unittest.TestCase):
    def test_el_nodo_se_importa_sin_torch_ni_numpy_ni_folder_paths(self):
        bloqueo = {nombre: None for nombre in ("torch", "numpy", "folder_paths")}
        with mock.patch.dict(sys.modules, bloqueo):
            recargado = importlib.reload(nodo)
        self.assertIn("Pupila", recargado.NODE_CLASS_MAPPINGS)
        importlib.reload(nodo)

    def test_el_nodo_no_importa_torch_numpy_ni_folder_paths_al_cargarse(self):
        fuente = (RAIZ / "src" / "pupila" / "nodo.py").read_text(encoding="utf-8")
        self.assertEqual(repo.problemas_de_importacion_en_el_modulo(fuente, ("torch", "numpy", "folder_paths")), [])

    def test_el_ayudante_ve_un_import_de_torch_arriba(self):
        self.assertEqual(len(repo.problemas_de_importacion_en_el_modulo("import torch\n", ("torch",))), 1)
        self.assertEqual(repo.problemas_de_importacion_en_el_modulo("def f():\n    import torch\n", ("torch",)), [])

    def test_la_raiz_es_un_paquete_que_da_los_dos_diccionarios_que_busca_ComfyUI(self):
        raiz_init = RAIZ / "__init__.py"
        self.assertTrue(raiz_init.is_file(), "falta __init__.py en la raíz: ComfyUI carga la carpeta del repositorio como un paquete")
        with tempfile.TemporaryDirectory() as tmp:
            destino = Path(tmp) / "pupila_de_prueba"
            destino.mkdir()
            (destino / "__init__.py").write_bytes(raiz_init.read_bytes())
            shutil.copytree(RAIZ / "src", destino / "src", ignore=shutil.ignore_patterns("__pycache__"))
            especificacion = importlib.util.spec_from_file_location("pupila_de_prueba", destino / "__init__.py",
                                                                    submodule_search_locations=[str(destino)])
            modulo = importlib.util.module_from_spec(especificacion)
            sys.modules["pupila_de_prueba"] = modulo
            try:
                especificacion.loader.exec_module(modulo)
                self.assertEqual(set(modulo.NODE_CLASS_MAPPINGS), {"Pupila"})
                self.assertEqual(modulo.NODE_DISPLAY_NAME_MAPPINGS, {"Pupila": "Pupila"})
                self.assertEqual(modulo.NODE_CLASS_MAPPINGS["Pupila"].__name__, "Pupila")
            finally:
                for nombre in [n for n in sys.modules if n == "pupila_de_prueba" or n.startswith("pupila_de_prueba.")]:
                    del sys.modules[nombre]


if __name__ == "__main__":
    unittest.main()
