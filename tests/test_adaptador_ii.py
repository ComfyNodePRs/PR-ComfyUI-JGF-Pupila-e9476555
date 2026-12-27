# SPDX-License-Identifier: GPL-3.0-or-later
"""F5 y J1 a J5: el adaptador, segunda parte. Con `insightface`, `onnxruntime`, `numpy` y `torch` falsos.

F5 · los 106 puntos: los índices 33–42 y 87–96, y nada más       J1 · la imagen de ComfyUI → lo que espera `insightface`
J2 · el detector que el núcleo recibe                  J3 · las sesiones, reutilizadas entre ejecuciones
J4 · el aviso «llega tarde» no sale cuando no toca         J5 · el adaptador y el núcleo juntos, con modelos falsos
"""
import contextlib
import os
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

import _ruta  # noqa: F401
from _fabrica import ajustes, imagen
from _modelo_falso import CONTENIDOS, PUNTOS_DE_INDICE, carpeta_de_modelos, huella_de, mundo, puntos_de_una_cara, tabla_de_serie
from _numpy_falso import Matriz, TensorFalso
from pupila import adaptador, huellas, nucleo
from pupila.huellas import ErrorDelModelo

DET, PUNTOS = "det_10g.onnx", "2d106det.onnx"
INDICES = list(range(33, 43)) + list(range(87, 97))


def obtener(carpeta, de_serie=None):
    return adaptador.obtener_modelos(str(carpeta), tabla_de_serie() if de_serie is None else de_serie)


# --- F5: los 106 puntos --------------------------------------------------------------------------------------------------

class F5_Los_puntos_de_los_ojos(unittest.TestCase):
    def test_F5_cada_punto_vale_su_indice_y_salen_exactamente_del_33_al_42_y_del_87_al_96(self):
        ojos = adaptador.leer_ojos(PUNTOS_DE_INDICE)
        self.assertEqual(len(ojos), 2)
        self.assertEqual([p for p in ojos[0]["contorno"]], [(float(i), float(i)) for i in range(33, 43)])
        self.assertEqual([p for p in ojos[1]["contorno"]], [(float(i), float(i)) for i in range(87, 97)])

    def test_F5_ningun_otro_punto_entra(self):
        usados = {x for ojo in adaptador.leer_ojos(PUNTOS_DE_INDICE) for x, _ in ojo["contorno"]}
        self.assertEqual(usados, {float(i) for i in INDICES})
        self.assertEqual(len(usados), 20)

    def test_F5_la_x_y_la_y_no_se_cruzan(self):
        matriz = [[float(i), 1000.0 + i] for i in range(106)]
        ojo = adaptador.leer_ojos(matriz)[0]
        self.assertEqual(ojo["contorno"][0], (33.0, 1033.0))
        self.assertEqual(ojo["contorno"][9], (42.0, 1042.0))

    def test_cada_ojo_es_un_ojo_crudo_de_diez_puntos_sin_centro(self):
        for ojo in adaptador.leer_ojos(PUNTOS_DE_INDICE):
            self.assertEqual(set(ojo), {"contorno", "centro"})
            self.assertIsNone(ojo["centro"])
            self.assertEqual(len(ojo["contorno"]), 10)
            for punto in ojo["contorno"]:
                self.assertIsInstance(punto, tuple)
                self.assertTrue(all(type(v) is float for v in punto))

    def test_acepta_filas_de_tuplas_y_cosas_con_len_y_corchetes_como_una_matriz_de_numpy(self):
        class Fila:
            def __init__(self, x, y):
                self.v = (x, y)

            def __len__(self):
                return 2

            def __getitem__(self, i):
                return self.v[i]

            def __iter__(self):
                return iter(self.v)

        tuplas = tuple((float(i), float(i)) for i in range(106))
        filas = [Fila(float(i), float(i)) for i in range(106)]
        for matriz in (tuplas, filas):
            self.assertEqual(adaptador.leer_ojos(matriz)[1]["contorno"][0], (87.0, 87.0))

    def test_los_valores_de_numpy_32_bits_salen_como_float_de_python(self):
        class Num:
            def __init__(self, v):
                self.v = v

            def __float__(self):
                return float(self.v)

        matriz = [[Num(i), Num(i)] for i in range(106)]
        self.assertEqual(adaptador.leer_ojos(matriz)[0]["contorno"][0], (33.0, 33.0))

    def test_no_toca_lo_que_recibe(self):
        matriz = [[float(i), float(i)] for i in range(106)]
        copia = [list(f) for f in matriz]
        adaptador.leer_ojos(matriz)
        self.assertEqual(matriz, copia)

    def test_F6_una_matriz_que_no_es_de_106_por_2_es_un_error_claro(self):
        for mala in ([[0.0, 0.0]] * 68, [[0.0, 0.0, 0.0]] * 106, [], 7, [[0.0, 0.0]] * 105 + [[0.0]]):
            with self.subTest(forma=repr(mala)[:30]):
                with self.assertRaises(ErrorDelModelo) as e:
                    adaptador.leer_ojos(mala)
                self.assertIn("Pupila no lee este modelo", str(e.exception))


# --- J1: la imagen ----------------------------------------------------------------------------------------------------------

def _esperado(valor):
    """Lo que `a_bgr_uint8` debe dar para un canal de 0 a 1: ×255, +0,5, recortado a 0–255 y truncado."""
    return int(min(max(valor * 255.0 + 0.5, 0.0), 255.0))


class J1_La_imagen_de_ComfyUI_para_insightface(unittest.TestCase):
    def test_un_pixel_rgb_sale_en_bgr_de_0_a_255(self):
        r = adaptador.a_bgr_uint8(Matriz([[[0.0, 0.5, 1.0]]]))
        self.assertEqual(r.tolist(), [[[255, 128, 0]]])
        self.assertEqual(r.dtype, "uint8")

    def test_lo_que_se_sale_de_0_a_1_se_recorta(self):
        self.assertEqual(adaptador.a_bgr_uint8(Matriz([[[-0.3, 1.7, 0.0]]])).tolist(), [[[0, 255, 0]]])

    def test_con_cuatro_canales_se_quita_el_alfa(self):
        r = adaptador.a_bgr_uint8(Matriz([[[0.2, 0.4, 0.6, 0.9]]]))
        self.assertEqual(r.shape, (1, 1, 3))
        self.assertEqual(r.tolist(), [[[_esperado(0.6), _esperado(0.4), _esperado(0.2)]]])

    def test_cada_pixel_va_a_su_sitio(self):
        pixeles = [[[y * 0.1, x * 0.1, (x + y) * 0.1] for x in range(3)] for y in range(2)]
        r = adaptador.a_bgr_uint8(Matriz(pixeles)).tolist()
        self.assertEqual((len(r), len(r[0]), len(r[0][0])), (2, 3, 3))
        for y in range(2):
            for x in range(3):
                rojo, verde, azul = pixeles[y][x]
                self.assertEqual(r[y][x], [_esperado(azul), _esperado(verde), _esperado(rojo)])

    def test_un_tensor_de_torch_se_pasa_a_numpy_con_detach_cpu_numpy(self):
        tensor = TensorFalso([[[0.0, 0.5, 1.0]]])
        self.assertEqual(adaptador.a_bgr_uint8(tensor).tolist(), [[[255, 128, 0]]])

    def test_una_imagen_de_menos_de_tres_canales_es_un_error_claro_y_no_una_matriz_rara(self):
        with self.assertRaises(ValueError) as e:
            adaptador.a_bgr_uint8(Matriz([[[0.1, 0.2]]]))
        self.assertIn("2 canales", str(e.exception))
        with self.assertRaises(ValueError):
            adaptador.a_bgr_uint8(Matriz([[0.1, 0.2]]))

    def test_no_cambia_lo_que_recibe(self):
        origen = Matriz([[[0.0, 0.5, 1.0]]])
        adaptador.a_bgr_uint8(origen)
        self.assertEqual(origen.tolist(), [[[0.0, 0.5, 1.0]]])

    def test_con_numpy_de_verdad_da_lo_mismo_que_la_cuenta_a_mano_y_es_contiguo(self):
        try:
            import numpy
        except ImportError:
            self.skipTest("numpy no está instalado aquí: esta prueba comprueba lo que numpy hace de verdad")
        azar = numpy.random.default_rng(7)
        for canales in (3, 4):
            with self.subTest(canales=canales):
                origen = azar.random((6, 7, canales), dtype="float32") * 1.4 - 0.2          # algo se sale de 0–1
                r = adaptador.a_bgr_uint8(origen)
                self.assertEqual((r.shape, str(r.dtype), r.flags["C_CONTIGUOUS"]), ((6, 7, 3), "uint8", True))
                for y in range(6):
                    for x in range(7):
                        rojo, verde, azul = (float(v) for v in origen[y, x, :3])
                        self.assertEqual([int(v) for v in r[y, x]], [_esperado(azul), _esperado(verde), _esperado(rojo)])


# --- J2: el detector -----------------------------------------------------------------------------------------------------------

class J2_El_detector_que_recibe_el_nucleo(unittest.TestCase):
    CAJA = (40, 20, 160, 130, 0.97)

    @contextlib.contextmanager
    def _detector(self, detecciones=None, puntos=None, convertir=None, **kw):
        """Carga los dos modelos falsos y da (detector, mundo, convertidas)."""
        convertidas = []

        def convertir_(pixeles):
            convertidas.append(pixeles)
            return ("bgr", pixeles)

        with carpeta_de_modelos() as carpeta, mundo(detecciones=detecciones or (lambda img, t: [self.CAJA]),
                                                    puntos=puntos or (lambda img, face: puntos_de_una_cara(tuple(face.bbox))),
                                                    **kw) as m:
            modelos = adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
            detector = adaptador.crear_detector(modelos, convertir or convertir_)
            yield detector, m, convertidas

    def test_devuelve_las_caras_y_dice_que_ve_candidatas(self):
        with self._detector() as (detector, _, _):
            r = detector(imagen(200, 140, "foto"), "normal", 0.3)
        self.assertEqual(set(r), {"caras", "ve_candidatas"})
        self.assertIs(r["ve_candidatas"], True)
        self.assertEqual(len(r["caras"]), 1)
        cara = r["caras"][0]
        self.assertEqual(cara["recuadro"], (40.0, 20.0, 160.0, 130.0))
        self.assertEqual(cara["puntuacion"], 0.97)
        self.assertEqual(len(cara["ojos"]), 2)
        self.assertEqual({k for ojo in cara["ojos"] for k in ojo}, {"contorno", "centro"})

    def test_sin_filas_no_hay_caras_pero_se_siguen_viendo_candidatas(self):
        with self._detector(detecciones=lambda img, t: []) as (detector, m, _):
            r = detector(imagen(200, 140, "foto"), "normal", 0.3)
        self.assertEqual(r, {"caras": [], "ve_candidatas": True})
        self.assertEqual([c[0] for c in m.modelos_creados[1].llamadas], [])

    def test_la_pasada_normal_pide_640_y_la_ampliada_1280_con_el_suelo_como_umbral_del_detector(self):
        with self._detector() as (detector, m, _):
            detector(imagen(200, 140, "foto"), "normal", 0.3)
            detector(imagen(200, 140, "foto"), "ampliada", 0.25)
        llamadas = m.modelos_creados[0].llamadas
        self.assertEqual([l[0] for l in llamadas], ["prepare", "detect", "prepare", "detect"])
        self.assertEqual(llamadas[0][2], {"det_thresh": 0.3})
        self.assertEqual(llamadas[2][2], {"det_thresh": 0.25})
        self.assertEqual((llamadas[1][2], llamadas[3][2]), ((640, 640), (1280, 1280)))
        self.assertEqual([(l[3], l[4]) for l in (llamadas[1], llamadas[3])], [(0, "default")] * 2)

    def test_el_detector_ve_todas_las_caras_sin_tope(self):
        with self._detector() as (detector, m, _):
            detector(imagen(200, 140, "foto"), "normal", 0.3)
        self.assertEqual(m.modelos_creados[0].llamadas[1][3], 0)

    def test_una_pasada_que_no_existe_es_un_error_y_no_se_calla(self):
        with self._detector() as (detector, _, _), self.assertRaises(ValueError) as e:
            detector(imagen(200, 140, "foto"), "rara", 0.3)
        self.assertIn("rara", str(e.exception))

    def test_el_modelo_de_puntos_se_llama_una_vez_por_cara_con_la_caja_y_la_misma_imagen_convertida(self):
        cajas = [[40, 20, 160, 130, 0.97], [300, 50, 380, 150, 0.41]]
        with self._detector(detecciones=lambda img, t: cajas) as (detector, m, _):
            r = detector(imagen(400, 200, "foto"), "normal", 0.3)
        self.assertEqual(len(r["caras"]), 2)
        gets = [l for l in m.modelos_creados[1].llamadas if l[0] == "get"]
        self.assertEqual([g[2] for g in gets], [(40.0, 20.0, 160.0, 130.0), (300.0, 50.0, 380.0, 150.0)])
        self.assertTrue(all(g[1] == ("bgr", "foto") for g in gets))
        self.assertEqual(m.modelos_creados[0].llamadas[1][1], ("bgr", "foto"))

    def test_las_caras_de_baja_puntuacion_tambien_llegan_para_que_el_nucleo_las_descarte(self):
        with self._detector(detecciones=lambda img, t: [[1, 1, 30, 30, 0.31]]) as (detector, _, _):
            r = detector(imagen(200, 140, "foto"), "normal", 0.3)
        self.assertEqual(r["caras"][0]["puntuacion"], 0.31)

    def test_la_imagen_se_convierte_una_vez_aunque_haya_dos_pasadas_y_otra_vez_con_otra_imagen(self):
        with self._detector() as (detector, _, convertidas):
            primera, segunda = imagen(200, 140, "una"), imagen(200, 140, "dos")
            detector(primera, "normal", 0.3)
            detector(primera, "ampliada", 0.3)
            self.assertEqual(convertidas, ["una"])
            detector(segunda, "normal", 0.3)
        self.assertEqual(convertidas, ["una", "dos"])

    def test_un_modelo_de_puntos_que_no_da_106_es_un_error_del_modelo_con_su_mensaje(self):
        with self._detector(puntos=lambda img, face: [[0.0, 0.0]] * 68) as (detector, _, _), self.assertRaises(ErrorDelModelo) as e:
            detector(imagen(200, 140, "foto"), "normal", 0.3)
        self.assertIn("esperaba 106 puntos", str(e.exception))

    def test_los_numeros_salen_como_float_de_python_aunque_el_detector_los_de_en_otro_tipo(self):
        class Num(float):
            pass

        with self._detector(detecciones=lambda img, t: [[Num(40), Num(20), Num(160), Num(130), Num(0.97)]]) as (detector, _, _):
            cara = detector(imagen(200, 140, "foto"), "normal", 0.3)["caras"][0]
        self.assertTrue(all(type(v) is float for v in cara["recuadro"]))
        self.assertIs(type(cara["puntuacion"]), float)


# --- J3: las sesiones --------------------------------------------------------------------------------------------------------

def cambiar_un_byte_sin_cambiar_la_fecha(ruta):
    antes = Path(ruta).stat()
    datos = bytearray(Path(ruta).read_bytes())
    datos[len(datos) // 2] ^= 0x01
    Path(ruta).write_bytes(bytes(datos))
    os.utime(ruta, ns=(antes.st_atime_ns, antes.st_mtime_ns))
    return bytes(datos)


class J3_Las_sesiones_entre_ejecuciones(unittest.TestCase):
    def test_con_la_misma_carpeta_y_las_mismas_huellas_no_se_crean_de_nuevo(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            a, b = obtener(carpeta), obtener(carpeta)
        self.assertEqual(len(m.llamadas_a_get_model), 2)
        self.assertIs(a["detector"], b["detector"])
        self.assertIs(a["puntos"], b["puntos"])

    def test_el_informe_es_el_mismo_en_la_segunda_ejecucion(self):
        with carpeta_de_modelos() as carpeta, mundo():
            a, b = obtener(carpeta), obtener(carpeta)
        self.assertEqual(a["entorno"], b["entorno"])
        self.assertEqual(len(a["entorno"]), 4)

    def test_la_huella_se_calcula_siempre_tambien_cuando_se_reutiliza(self):
        with carpeta_de_modelos() as carpeta, mundo(), mock.patch.object(huellas, "huella_de_fichero", wraps=huellas.huella_de_fichero) as espia:
            obtener(carpeta)
            obtener(carpeta)
            obtener(carpeta)
        self.assertEqual(espia.call_count, 6)

    def test_si_cambia_la_carpeta_se_crean_de_nuevo(self):
        with carpeta_de_modelos() as una, carpeta_de_modelos() as otra, mundo() as m:
            a = obtener(una)
            b = obtener(otra)
        self.assertEqual(len(m.llamadas_a_get_model), 4)
        self.assertIsNot(a["detector"], b["detector"])

    def test_solo_se_guarda_la_ultima_carpeta(self):
        with carpeta_de_modelos() as una, carpeta_de_modelos() as otra, mundo() as m:
            obtener(una)
            obtener(otra)
            obtener(una)
        self.assertEqual(len(m.llamadas_a_get_model), 6)

    def test_si_cambian_las_huellas_se_crean_de_nuevo_aunque_el_tamano_y_la_fecha_sean_los_mismos(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            a = obtener(carpeta)
            nuevo = cambiar_un_byte_sin_cambiar_la_fecha(carpeta / DET)
            de_serie = {DET: huella_de(nuevo), PUNTOS: huella_de(CONTENIDOS[PUNTOS])}
            b = obtener(carpeta, de_serie)
        self.assertEqual(len(m.llamadas_a_get_model), 4)
        self.assertIsNot(a["detector"], b["detector"])
        self.assertIs(a["puntos"] is b["puntos"], False)

    def test_si_un_fichero_ya_no_vale_se_rechaza_y_no_se_devuelven_las_sesiones_de_antes(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            obtener(carpeta)
            (carpeta / DET).write_bytes(b"otra cosa")
            with self.assertRaises(ErrorDelModelo) as e:
                obtener(carpeta)
        self.assertIn("la huella de det_10g.onnx no coincide", str(e.exception))
        self.assertEqual(len(m.llamadas_a_get_model), 2)

    def test_si_el_fichero_vuelve_a_ser_el_de_antes_se_reutilizan_las_sesiones_de_antes(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            a = obtener(carpeta)
            (carpeta / DET).write_bytes(b"otra cosa")
            with self.assertRaises(ErrorDelModelo):
                obtener(carpeta)
            (carpeta / DET).write_bytes(CONTENIDOS[DET])
            b = obtener(carpeta)
        self.assertEqual(len(m.llamadas_a_get_model), 2)
        self.assertIs(a["detector"], b["detector"])

    def test_si_falla_al_crear_la_segunda_sesion_no_queda_nada_guardado_a_medias(self):
        with carpeta_de_modelos() as carpeta, mundo(falla_con={PUNTOS: RuntimeError("no hay memoria")}) as m:
            for _ in range(2):
                with self.assertRaises(ErrorDelModelo) as e:
                    obtener(carpeta)
                self.assertIn("insightface no pudo abrir 2d106det.onnx", str(e.exception))
            self.assertEqual(len(m.llamadas_a_get_model), 4)            # las dos veces se intentaron las dos
            m.falla_con.clear()
            obtener(carpeta)
            self.assertEqual(len(m.llamadas_a_get_model), 6)
            obtener(carpeta)
            self.assertEqual(len(m.llamadas_a_get_model), 6)

    def test_un_fallo_al_recrear_no_estropea_lo_que_ya_estaba_guardado(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            a = obtener(carpeta)
            nuevo = cambiar_un_byte_sin_cambiar_la_fecha(carpeta / DET)
            m.falla_con[PUNTOS] = RuntimeError("no hay memoria")
            with self.assertRaises(ErrorDelModelo):
                obtener(carpeta, {DET: huella_de(nuevo), PUNTOS: huella_de(CONTENIDOS[PUNTOS])})
            Path(carpeta / DET).write_bytes(CONTENIDOS[DET])
            m.falla_con.clear()
            b = obtener(carpeta)
        self.assertIs(a["detector"], b["detector"])

    def test_la_telemetria_se_apaga_una_sola_vez_aunque_se_creen_las_sesiones_otra_vez(self):
        with carpeta_de_modelos() as una, carpeta_de_modelos() as otra, mundo() as m:
            obtener(una)
            obtener(otra)
            obtener(una)
        self.assertEqual(m.eventos.count("telemetría"), 1)
        self.assertEqual(m.eventos.index("telemetría"), 0)

    def test_la_carpeta_que_no_existe_sigue_siendo_el_error_de_siempre(self):
        with mundo(), self.assertRaises(ErrorDelModelo) as e:
            adaptador.obtener_modelos("/no/existe/buffalo_l", tabla_de_serie())
        self.assertIn("Pupila no descarga modelos", str(e.exception))

    def test_cargar_modelos_sigue_creando_las_sesiones_siempre(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
            adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
        self.assertEqual(len(m.llamadas_a_get_model), 4)

    def test_las_sesiones_se_piden_con_cpu_tambien_las_que_se_reutilizan(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            obtener(carpeta)
            obtener(carpeta)
        self.assertTrue(all(k["providers"] == ["CPUExecutionProvider"] for _, k in m.llamadas_a_get_model))


# --- J4: la variable de albumentations en la segunda ejecución -------------------------------------------------------------------

class J4_El_llega_tarde_falso(unittest.TestCase):
    def test_tras_cargar_nosotros_albumentations_no_hay_un_llega_tarde_en_la_ejecucion_siguiente(self):
        with carpeta_de_modelos() as carpeta, mundo(importa_albumentations=True):
            primera = obtener(carpeta)
            segunda = obtener(carpeta)
        for e in (primera["entorno"], segunda["entorno"]):
            self.assertFalse([l for l in e if "llega tarde" in l], e)

    def test_tampoco_cuando_se_vuelven_a_crear_las_sesiones(self):
        with carpeta_de_modelos() as una, carpeta_de_modelos() as otra, mundo(importa_albumentations=True):
            obtener(una)
            segunda = obtener(otra)
        self.assertEqual(len(segunda["entorno"]), 4)

    def test_ni_con_cargar_modelos_llamado_dos_veces(self):
        with carpeta_de_modelos() as carpeta, mundo(importa_albumentations=True):
            adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
            segunda = adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
        self.assertEqual(len(segunda["entorno"]), 4)

    def test_si_otro_nodo_la_habia_cargado_antes_se_dice_en_la_primera_y_en_todas_las_siguientes(self):
        with carpeta_de_modelos() as carpeta, mundo():
            sys.modules["albumentations"] = types.ModuleType("albumentations")
            a, b = obtener(carpeta), obtener(carpeta)
        for e in (a["entorno"], b["entorno"]):
            self.assertEqual(len([l for l in e if "llega tarde" in l]), 1)
        self.assertEqual(a["entorno"], b["entorno"])

    def test_si_el_usuario_la_tenia_definida_con_otro_valor_se_dice_cada_vez(self):
        with carpeta_de_modelos() as carpeta, mundo(importa_albumentations=True):
            os.environ[adaptador.VARIABLE_DE_ALBUMENTATIONS] = "0"
            a, b = obtener(carpeta), obtener(carpeta)
        self.assertEqual(len([l for l in a["entorno"] if "definida por ti: 0" in l]), 1)
        self.assertEqual(a["entorno"], b["entorno"])

    def test_un_primer_intento_rechazado_no_deja_recordado_nada_de_la_variable(self):
        with carpeta_de_modelos() as carpeta, mundo(importa_albumentations=True):
            (carpeta / DET).write_bytes(b"mal")
            with self.assertRaises(ErrorDelModelo):
                obtener(carpeta)
            (carpeta / DET).write_bytes(CONTENIDOS[DET])
            r = obtener(carpeta)
        self.assertEqual(len(r["entorno"]), 4)

    def test_olvidar_el_proceso_olvida_tambien_las_sesiones_y_lo_de_la_variable(self):
        with carpeta_de_modelos() as carpeta, mundo(importa_albumentations=True) as m:
            obtener(carpeta)
            adaptador._olvidar_el_proceso()
            sys.modules.pop("albumentations", None)
            obtener(carpeta)
        self.assertEqual(len(m.llamadas_a_get_model), 4)


# --- J5: el adaptador y el núcleo juntos ----------------------------------------------------------------------------------------

class J5_Adaptador_y_nucleo_juntos(unittest.TestCase):
    def _lote(self, detecciones, puntos=None, mandos=None, **kw):
        with carpeta_de_modelos() as carpeta, mundo(detecciones=detecciones,
                                                    puntos=puntos or (lambda img, face: puntos_de_una_cara(tuple(face.bbox))), **kw) as m:
            detector, entorno = adaptador.preparar_detector(str(carpeta), tabla_de_serie(), convertir=lambda p: ("bgr", p))
            resultado = nucleo.procesar_lote([imagen(200, 140, "foto")], detector, mandos or ajustes(), entorno)
        return resultado, entorno, m

    def test_una_cara_dos_ojos_usables_y_el_entorno_al_principio_del_informe(self):
        r, entorno, _ = self._lote(lambda img, t: [[40, 20, 160, 130, 0.97]])
        self.assertEqual((r["n_caras"], r["n_ojos"]), (1, 2))
        self.assertEqual(r["informe"].split("\n")[:4], entorno)
        self.assertEqual(len(entorno), 4)

    def test_sin_caras_el_lote_sigue_y_dice_que_no_hay(self):
        r, _, _ = self._lote(lambda img, t: [])
        self.assertEqual((r["n_caras"], r["n_ojos"]), (0, 0))
        self.assertIn("0 caras", r["informe"])

    def test_con_la_busqueda_ampliada_el_detector_se_llama_en_las_dos_pasadas(self):
        _, _, m = self._lote(lambda img, t: [[40, 20, 160, 130, 0.97]], mandos=ajustes(busqueda=True))
        entradas = [l[2] for l in m.modelos_creados[0].llamadas if l[0] == "detect"]
        self.assertEqual(entradas, [(640, 640), (1280, 1280)])

    def test_un_punto_que_no_es_un_numero_lo_para_el_nucleo_como_dato_invalido_del_detector(self):
        def puntos(img, face):
            matriz = puntos_de_una_cara(tuple(face.bbox))
            matriz[35] = [float("nan"), 1.0]
            return matriz
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            self._lote(lambda img, t: [[40, 20, 160, 130, 0.97]], puntos=puntos)
        self.assertIn("imagen 1", str(e.exception))

    def test_un_modelo_de_68_puntos_sube_como_error_del_modelo_sin_envolver(self):
        with self.assertRaises(ErrorDelModelo) as e:
            self._lote(lambda img, t: [[40, 20, 160, 130, 0.97]], puntos=lambda img, face: [[0.0, 0.0]] * 68)
        self.assertIn("Pupila no lee este modelo", str(e.exception))

    def test_los_ojos_salen_con_sus_nombres_de_izquierda_y_derecha_de_la_imagen(self):
        r, _, _ = self._lote(lambda img, t: [[40, 20, 160, 130, 0.97]])
        self.assertIn("Ojo izquierda de la imagen: usable", r["informe"])
        self.assertIn("Ojo derecha de la imagen: usable", r["informe"])


if __name__ == "__main__":
    unittest.main()
