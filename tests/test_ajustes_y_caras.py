# SPDX-License-Identifier: GPL-3.0-or-later
"""E19, B9, F2, F8, C12, E2 (filtro), C1 a C7: validar los mandos y las caras del detector, filtrar y numerar."""
import copy
import itertools
import math
import unittest

import _ruta  # noqa: F401
from _fabrica import ajustes, cara_cruda, ojo_crudo
from pupila import nucleo


class E19_Validar_ajustes(unittest.TestCase):
    def test_devuelve_una_copia_con_los_tipos_fijados(self):
        original = ajustes(margen=1, suavizado=0, umbral=1, ojo_minimo=12)
        copia = nucleo.validar_ajustes(original)
        self.assertIsNot(copia, original)
        for clave in ("margen", "suavizado", "umbral", "ojo_minimo"):
            self.assertIs(type(copia[clave]), float, clave)
        self.assertIs(copia["ojos_dudosos"], True)
        self.assertIs(copia["busqueda"], False)
        self.assertEqual(original, ajustes(margen=1, suavizado=0, umbral=1, ojo_minimo=12))  # no se toca
        self.assertIs(type(original["margen"]), int)

    def test_margen_fuera_de_rango_dice_el_nombre_y_el_valor(self):
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(ajustes(margen=1.2))
        self.assertIn("margen fuera de 0–1: 1,2", str(e.exception))

    def test_cada_mando_de_0_a_1_da_su_propio_error(self):
        for clave, valor in (("margen", -0.1), ("suavizado", 1.5), ("umbral", 2)):
            with self.subTest(clave=clave):
                with self.assertRaises(nucleo.ErrorDeEntrada) as e:
                    nucleo.validar_ajustes(ajustes(**{clave: valor}))
                self.assertIn(clave, str(e.exception))

    def test_nan_infinito_texto_none_y_bool_son_error(self):
        for clave in ("margen", "suavizado", "umbral", "ojo_minimo"):
            for valor in (math.nan, math.inf, -math.inf, "0.5", None, True, False, [0.5]):
                with self.subTest(clave=clave, valor=valor):
                    with self.assertRaises(nucleo.ErrorDeEntrada) as e:
                        nucleo.validar_ajustes(ajustes(**{clave: valor}))
                    self.assertIn(clave, str(e.exception))

    def test_los_limites_0_y_1_valen(self):
        for valor in (0, 1, 0.0, 1.0):
            for clave in ("margen", "suavizado", "umbral"):
                with self.subTest(clave=clave, valor=valor):
                    self.assertEqual(nucleo.validar_ajustes(ajustes(**{clave: valor}))[clave], float(valor))

    def test_ojo_minimo_negativo_es_error_y_0_vale(self):
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(ajustes(ojo_minimo=-1))
        self.assertIn("ojo_minimo", str(e.exception))
        self.assertEqual(nucleo.validar_ajustes(ajustes(ojo_minimo=0))["ojo_minimo"], 0.0)
        self.assertEqual(nucleo.validar_ajustes(ajustes(ojo_minimo=500))["ojo_minimo"], 500.0)

    def test_los_booleanos_son_booleanos_exactos(self):
        for clave in ("ojos_dudosos", "busqueda"):
            for valor in (1, 0, "si", None, 1.0):
                with self.subTest(clave=clave, valor=valor):
                    with self.assertRaises(nucleo.ErrorDeEntrada) as e:
                        nucleo.validar_ajustes(ajustes(**{clave: valor}))
                    self.assertIn(clave, str(e.exception))

    def test_falta_o_sobra_una_clave(self):
        sin = ajustes()
        del sin["umbral"]
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(sin)
        self.assertIn("umbral", str(e.exception))
        con = ajustes()
        con["de_mas"] = 1
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(con)
        self.assertIn("de_mas", str(e.exception))

    def test_9_todos_los_fallos_van_juntos_en_un_solo_error_uno_por_linea(self):
        malo = ajustes(margen=1.2, suavizado=-0.5, umbral=math.nan, ojo_minimo=-1, ojos_dudosos=1, busqueda="no")
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(malo)
        lineas = str(e.exception).split("\n")
        self.assertEqual(len(lineas), 6)
        for linea, nombre in zip(lineas, ("margen", "suavizado", "umbral", "ojo_minimo", "ojos_dudosos", "busqueda")):
            self.assertTrue(linea.startswith(nombre), linea)
        self.assertEqual(lineas[0], "margen fuera de 0–1: 1,2")

    def test_9_un_solo_fallo_es_una_sola_linea(self):
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(ajustes(umbral=2))
        self.assertEqual(str(e.exception), "umbral fuera de 0–1: 2")

    def test_9_las_claves_que_faltan_o_sobran_van_en_el_mismo_mensaje_y_no_se_validan(self):
        malo = ajustes(margen=5)
        del malo["umbral"]
        malo["de_mas"] = 1
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.validar_ajustes(malo)
        lineas = str(e.exception).split("\n")
        self.assertEqual(len(lineas), 3)
        self.assertIn("umbral", lineas[0])
        self.assertIn("de_mas", lineas[1])
        self.assertTrue(lineas[2].startswith("margen"))

    def test_lo_que_no_es_un_diccionario_es_error_de_entrada(self):
        for valor in (None, [], "ajustes", 3):
            with self.subTest(valor=valor), self.assertRaises(nucleo.ErrorDeEntrada):
                nucleo.validar_ajustes(valor)

    def test_los_dos_errores_son_value_error_y_distintos(self):
        self.assertTrue(issubclass(nucleo.ErrorDeEntrada, ValueError))
        self.assertTrue(issubclass(nucleo.ErrorDelDetector, ValueError))
        self.assertFalse(issubclass(nucleo.ErrorDeEntrada, nucleo.ErrorDelDetector))
        self.assertFalse(issubclass(nucleo.ErrorDelDetector, nucleo.ErrorDeEntrada))


def _rota(cambio):
    cara = cara_cruda()
    cambio(cara)
    return cara


class B9_F2_F8_Validar_cara_cruda(unittest.TestCase):
    def _debe_fallar(self, cara, *palabras, posicion=3):
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nucleo.validar_cara_cruda(cara, posicion)
        mensaje = str(e.exception)
        self.assertTrue(mensaje.startswith("el detector devolvió datos inválidos: cara 3 de la búsqueda normal (por orden de llegada): "), mensaje)
        self.assertNotIn("imagen", mensaje)  # el número de imagen lo antepone solo `procesar_lote`
        for palabra in palabras:
            self.assertIn(palabra, mensaje)

    def test_una_cara_buena_vuelve_la_misma_sin_copiar(self):
        cara = cara_cruda()
        self.assertIs(nucleo.validar_cara_cruda(cara, 1), cara)

    def test_B9_nan_e_infinito_en_cualquier_sitio(self):
        for malo in (math.nan, math.inf, -math.inf):
            with self.subTest(malo=malo, donde="recuadro"):
                self._debe_fallar(cara_cruda(recuadro=(0, 0, malo, 10)), "recuadro")
            with self.subTest(malo=malo, donde="puntuacion"):
                self._debe_fallar(cara_cruda(puntuacion=malo), "puntuación")
            with self.subTest(malo=malo, donde="contorno"):
                ojo = ojo_crudo(190, 250, 60)
                ojo["contorno"][2] = (malo, 3.0)
                self._debe_fallar(cara_cruda(ojos=[ojo, ojo_crudo(310, 250, 60)]), "contorno")
            with self.subTest(malo=malo, donde="centro"):
                self._debe_fallar(cara_cruda(ojos=[{"contorno": None, "centro": (malo, 1.0)}, ojo_crudo(310, 250, 60)]), "centro")

    def test_F2_caja_invertida_y_puntuacion_fuera_de_rango(self):
        self._debe_fallar(cara_cruda(recuadro=(50, 50, 10, 90)), "recuadro")
        self._debe_fallar(cara_cruda(recuadro=(10, 90, 50, 50)), "recuadro")
        self._debe_fallar(cara_cruda(recuadro=(10, 10, 10, 50)), "recuadro")
        self._debe_fallar(cara_cruda(puntuacion=1.7), "puntuación")
        self._debe_fallar(cara_cruda(puntuacion=-0.1), "puntuación")

    def test_F2_el_recuadro_que_redondea_a_area_0_se_rechaza_aqui_y_no_en_iou(self):
        self._debe_fallar(cara_cruda(recuadro=(0, 0, 0.3, 50)), "recuadro")            # ancho 0,3 → área 0
        self._debe_fallar(cara_cruda(recuadro=(0.6, 0, 1.4, 50)), "recuadro")          # ancho 0,8 → 1 pero va de 1 a 1
        nucleo.validar_cara_cruda(cara_cruda(recuadro=(0.4, 0, 1.6, 50)), 1)         # de 0 a 2: vale

    def test_un_recuadro_de_exactamente_1_px_de_ancho_o_de_alto_vale(self):
        for recuadro in ((0, 0, 1, 1), (0, 0, 1, 50), (0, 0, 50, 1), (9.5, 9.5, 10.5, 10.5)):
            with self.subTest(recuadro=recuadro):
                nucleo.validar_cara_cruda(cara_cruda(recuadro=recuadro), 1)

    def test_las_puntuaciones_0_y_1_valen_y_un_pelo_mas_alla_no(self):
        for puntuacion in (0, 1, 0.0, 1.0):
            with self.subTest(puntuacion=puntuacion):
                nucleo.validar_cara_cruda(cara_cruda(puntuacion=puntuacion), 1)
        for puntuacion in (-1e-9, 1.0000001):
            with self.subTest(puntuacion=puntuacion):
                self._debe_fallar(cara_cruda(puntuacion=puntuacion), "puntuación")

    def test_8_cada_regla_del_recuadro_da_su_propio_motivo(self):
        casos = [
            ((50, 50, 10, 90), "invertido"),            # x2 menor que x1
            ((10, 90, 50, 50), "invertido"),            # y2 menor que y1
            ((10, 10, 10, 50), "invertido"),            # sin ancho
            ((0, 0, 0.3, 50), "área 0 ("),              # el ancho redondeado es 0
            ((0, 0, 50, 0.4), "área 0 ("),              # el alto redondeado es 0
            ((0.6, 0, 1.4, 50), "cuatro coordenadas"),  # el ancho redondea a 1 pero va de 1 a 1
            ((0, 0.6, 50, 1.4), "cuatro coordenadas"),
        ]
        for recuadro, motivo in casos:
            with self.subTest(recuadro=recuadro):
                with self.assertRaises(nucleo.ErrorDelDetector) as e:
                    nucleo.validar_cara_cruda(cara_cruda(recuadro=recuadro), 1)
                self.assertIn(motivo, str(e.exception))
                for otro in {"invertido", "área 0 (", "cuatro coordenadas"} - {motivo}:
                    self.assertNotIn(otro, str(e.exception))

    def test_F2_faltan_claves_o_no_es_un_diccionario(self):
        for clave in ("recuadro", "puntuacion", "ojos"):
            cara = cara_cruda()
            del cara[clave]
            with self.subTest(clave=clave):
                self._debe_fallar(cara, clave if clave != "puntuacion" else "puntuación")
        for valor in (None, [], "cara", 3):
            with self.subTest(valor=valor):
                self._debe_fallar(valor)

    def test_el_recuadro_tiene_que_ser_cuatro_numeros(self):
        for malo in ((1, 2, 3), (1, 2, 3, 4, 5), "abcd", None, (1, 2, "3", 4)):
            with self.subTest(malo=malo):
                self._debe_fallar(cara_cruda(recuadro=malo), "recuadro")

    def test_ojos_que_no_son_dos(self):
        for ojos in ([], [ojo_crudo(1, 1, 60)], [ojo_crudo(1, 1, 60)] * 3, None, "dos"):
            with self.subTest(ojos=ojos):
                cara = cara_cruda()
                cara["ojos"] = ojos
                self._debe_fallar(cara, "ojos")

    def test_un_ojo_sin_contorno_ni_centro_o_que_no_es_un_diccionario(self):
        self._debe_fallar(cara_cruda(ojos=[{"contorno": None, "centro": None}, ojo_crudo(310, 250, 60)]), "ojo")
        self._debe_fallar(cara_cruda(ojos=[{}, ojo_crudo(310, 250, 60)]), "ojo")
        self._debe_fallar(cara_cruda(ojos=[None, ojo_crudo(310, 250, 60)]), "ojo")

    def test_contorno_de_cinco_puntos_se_rechaza_y_de_seis_vale(self):
        cinco = {"contorno": [(0, 0), (5, 0), (10, 5), (5, 10), (0, 5)], "centro": None}
        self._debe_fallar(cara_cruda(ojos=[cinco, ojo_crudo(310, 250, 60)]), "contorno")
        seis = {"contorno": [(0, 0), (5, 0), (10, 5), (5, 10), (0, 10), (0, 5)], "centro": None}
        nucleo.validar_cara_cruda(cara_cruda(ojos=[seis, ojo_crudo(310, 250, 60)]), 1)

    def test_un_punto_mal_hecho(self):
        for punto in ((1,), (1, 2, 3), "ab", None, (1, "2")):
            ojo = ojo_crudo(190, 250, 60)
            ojo["contorno"][1] = punto
            with self.subTest(punto=punto):
                self._debe_fallar(cara_cruda(ojos=[ojo, ojo_crudo(310, 250, 60)]), "contorno")

    def test_un_centro_mal_hecho(self):
        for centro in ((1,), (1, 2, 3), "ab", (1, "2")):
            with self.subTest(centro=centro):
                self._debe_fallar(cara_cruda(ojos=[{"contorno": None, "centro": centro}, ojo_crudo(310, 250, 60)]), "centro")

    def test_un_ojo_con_solo_centro_vale_y_con_contorno_y_centro_tambien(self):
        nucleo.validar_cara_cruda(cara_cruda(ojos=[{"contorno": None, "centro": (190.0, 250.0)}, ojo_crudo(310, 250, 60)]), 1)
        ojo = ojo_crudo(190, 250, 60)
        ojo["centro"] = (190.0, 250.0)
        nucleo.validar_cara_cruda(cara_cruda(ojos=[ojo, ojo_crudo(310, 250, 60)]), 1)

    def test_F8_el_bool_no_pasa_en_ningun_sitio(self):
        for bool_ in (True, False):
            with self.subTest(bool_=bool_, donde="recuadro"):
                self._debe_fallar(cara_cruda(recuadro=(bool_, 0, 100, 100)), "recuadro")
                self._debe_fallar(cara_cruda(recuadro=(0, 0, 100, bool_)), "recuadro")
            with self.subTest(bool_=bool_, donde="puntuacion"):
                self._debe_fallar(cara_cruda(puntuacion=bool_), "puntuación")
            with self.subTest(bool_=bool_, donde="contorno"):
                ojo = ojo_crudo(190, 250, 60)
                ojo["contorno"][0] = (bool_, 3.0)
                self._debe_fallar(cara_cruda(ojos=[ojo, ojo_crudo(310, 250, 60)]), "contorno")
            with self.subTest(bool_=bool_, donde="centro"):
                self._debe_fallar(cara_cruda(ojos=[{"contorno": None, "centro": (bool_, 5.0)}, ojo_crudo(310, 250, 60)]), "centro")

    def test_el_mensaje_lleva_la_cara_que_se_pasa_y_ninguna_imagen(self):
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nucleo.validar_cara_cruda(cara_cruda(puntuacion=9), 12)
        self.assertIn("cara 12 de la búsqueda normal", str(e.exception))
        self.assertNotIn("imagen", str(e.exception))

    def test_no_cambia_lo_que_recibe(self):
        cara = cara_cruda()
        antes = copy.deepcopy(cara)
        nucleo.validar_cara_cruda(cara, 1)
        self.assertEqual(cara, antes)

    def test_no_exige_que_el_recuadro_caiga_dentro_de_la_imagen(self):
        nucleo.validar_cara_cruda(cara_cruda(recuadro=(-50, -20, 4000, 5000)), 1)


class C12_Filtrar_por_umbral(unittest.TestCase):
    def _caras(self, *puntuaciones):
        return [cara_cruda(recuadro=(10 * k, 0, 10 * k + 50, 50), puntuacion=p) for k, p in enumerate(puntuaciones)]

    def test_049_con_umbral_050_se_descarta_y_050_se_acepta(self):
        caras = self._caras(0.49, 0.50)
        aceptadas, descartadas = nucleo.filtrar_por_umbral(caras, 0.5, 0.3)
        self.assertEqual([c["puntuacion"] for c in aceptadas], [0.50])
        self.assertEqual(descartadas, [{"recuadro": caras[0]["recuadro"], "puntuacion": 0.49}])

    def test_las_de_menos_que_el_suelo_no_se_mencionan(self):
        aceptadas, descartadas = nucleo.filtrar_por_umbral(self._caras(0.29, 0.30, 0.31, 0.95), 0.5, 0.3)
        self.assertEqual([d["puntuacion"] for d in descartadas], [0.30, 0.31])
        self.assertEqual([c["puntuacion"] for c in aceptadas], [0.95])

    def test_conserva_el_orden_de_llegada_en_las_dos_listas(self):
        aceptadas, descartadas = nucleo.filtrar_por_umbral(self._caras(0.9, 0.4, 0.6, 0.35, 0.7), 0.5, 0.3)
        self.assertEqual([c["puntuacion"] for c in aceptadas], [0.9, 0.6, 0.7])
        self.assertEqual([d["puntuacion"] for d in descartadas], [0.4, 0.35])

    def test_umbral_menor_que_el_suelo_no_descarta_nada(self):
        aceptadas, descartadas = nucleo.filtrar_por_umbral(self._caras(0.1, 0.2, 0.25), 0.2, 0.3)
        self.assertEqual(descartadas, [])
        self.assertEqual([c["puntuacion"] for c in aceptadas], [0.2, 0.25])

    def test_10_lo_devuelto_son_copias_y_modificarlas_no_toca_lo_que_entro(self):
        caras = [cara_cruda(recuadro=[0, 0, 50, 50], puntuacion=0.9), cara_cruda(recuadro=[60, 0, 110, 50], puntuacion=0.4)]
        antes = copy.deepcopy(caras)
        aceptadas, descartadas = nucleo.filtrar_por_umbral(caras, 0.5, 0.3)
        self.assertIsNot(aceptadas[0], caras[0])
        aceptadas[0]["recuadro"][0] = 999
        aceptadas[0]["ojos"][0]["contorno"].append((1, 1))
        aceptadas[0]["puntuacion"] = 0.0
        descartadas[0]["recuadro"][0] = 999
        descartadas[0]["puntuacion"] = 0.0
        self.assertEqual(caras, antes)

    def test_las_descartadas_solo_llevan_recuadro_y_puntuacion(self):
        _, descartadas = nucleo.filtrar_por_umbral(self._caras(0.4), 0.5, 0.3)
        self.assertEqual(set(descartadas[0]), {"recuadro", "puntuacion"})

    def test_sin_caras(self):
        self.assertEqual(nucleo.filtrar_por_umbral([], 0.5, 0.3), ([], []))

    def test_umbral_0_acepta_todas_y_umbral_1_solo_las_de_1(self):
        todas = self._caras(0.0, 0.5, 1.0)
        self.assertEqual(len(nucleo.filtrar_por_umbral(todas, 0.0, 0.3)[0]), 3)
        aceptadas, descartadas = nucleo.filtrar_por_umbral(todas, 1.0, 0.3)
        self.assertEqual([c["puntuacion"] for c in aceptadas], [1.0])
        self.assertEqual([d["puntuacion"] for d in descartadas], [0.5])

    def test_no_cambia_lo_que_recibe(self):
        caras = self._caras(0.9, 0.4)
        antes = copy.deepcopy(caras)
        nucleo.filtrar_por_umbral(caras, 0.5, 0.3)
        self.assertEqual(caras, antes)


def _con_area(ancho, alto, x=0.0, y=0.0, puntuacion=0.9):
    return cara_cruda(recuadro=(x, y, x + ancho, y + alto), puntuacion=puntuacion)


class C1_a_C7_Numerar_caras(unittest.TestCase):
    def _numeros(self, caras):
        return [(c["recuadro"], c["numero"]) for c in nucleo.numerar_caras(caras)]

    def test_C1_por_area_de_mayor_a_menor(self):
        caras = [_con_area(10, 10), _con_area(20, 20), _con_area(25, 10)]       # 100, 400, 250
        resultado = nucleo.numerar_caras(caras)
        self.assertEqual([(c["numero"], nucleo.area_redondeada(c["recuadro"])) for c in resultado], [(1, 400), (2, 250), (3, 100)])

    def test_C2_las_seis_permutaciones_dan_la_misma_numeracion(self):
        base = [_con_area(10, 10, x=5), _con_area(20, 20, x=50), _con_area(25, 10, x=90)]
        esperado = None
        for orden in itertools.permutations(base):
            numeracion = self._numeros(list(orden))
            esperado = esperado or numeracion
            self.assertEqual(numeracion, esperado)

    def test_C3_igual_area_gana_la_puntuacion(self):
        caras = [_con_area(10, 10, puntuacion=0.8), _con_area(10, 10, x=30, puntuacion=0.9)]
        self.assertEqual([c["puntuacion"] for c in nucleo.numerar_caras(caras)], [0.9, 0.8])

    def test_C4_igual_area_y_puntuacion_menor_x_y_despues_menor_y(self):
        caras = [_con_area(10, 10, x=40), _con_area(10, 10, x=5)]
        self.assertEqual([c["recuadro"][0] for c in nucleo.numerar_caras(caras)], [5, 40])
        caras = [_con_area(10, 10, x=5, y=70), _con_area(10, 10, x=5, y=3)]
        self.assertEqual([c["recuadro"][1] for c in nucleo.numerar_caras(caras)], [3, 70])

    def test_C4_la_x_se_compara_sin_redondear(self):
        caras = [_con_area(10, 10, x=5.4), _con_area(10, 10, x=5.2)]
        self.assertEqual([c["recuadro"][0] for c in nucleo.numerar_caras(caras)], [5.2, 5.4])

    def test_C5_dos_clones_conservan_el_orden_de_llegada_siempre(self):
        a = cara_cruda(recuadro=(0, 0, 10, 10), ojos=[ojo_crudo(1, 1, 6), ojo_crudo(5, 5, 6)])
        b = copy.deepcopy(a)
        b["ojos"][0] = ojo_crudo(2, 2, 6)
        for _ in range(100):
            resultado = nucleo.numerar_caras([a, b])
            self.assertEqual([c["ojos"][0]["contorno"][0] for c in resultado], [a["ojos"][0]["contorno"][0], b["ojos"][0]["contorno"][0]])
            self.assertEqual([c["numero"] for c in resultado], [1, 2])

    def test_C6_el_area_es_ancho_y_alto_redondeados_no_coordenadas(self):
        a = cara_cruda(recuadro=(10.3, 20.2, 110.7, 120.6), puntuacion=0.90)
        b = cara_cruda(recuadro=(500.6, 300.9, 600.8, 401.1), puntuacion=0.95)
        self.assertEqual(nucleo.area_redondeada(a["recuadro"]), 10000)
        self.assertEqual(nucleo.area_redondeada(b["recuadro"]), 10000)
        for orden in ([a, b], [b, a]):
            self.assertEqual([c["puntuacion"] for c in nucleo.numerar_caras(orden)], [0.95, 0.90])

    def test_C7_una_sola_cara_es_la_1(self):
        resultado = nucleo.numerar_caras([_con_area(30, 30)])
        self.assertEqual([c["numero"] for c in resultado], [1])

    def test_sin_caras_lista_vacia(self):
        self.assertEqual(nucleo.numerar_caras([]), [])

    def test_devuelve_lista_nueva_con_caras_nuevas_y_no_toca_las_de_entrada(self):
        caras = [_con_area(10, 10), _con_area(20, 20)]
        antes = copy.deepcopy(caras)
        resultado = nucleo.numerar_caras(caras)
        self.assertEqual(caras, antes)
        self.assertNotIn("numero", caras[0])
        for entrada in caras:
            for salida in resultado:
                self.assertIsNot(entrada, salida)
                self.assertIsNot(entrada["ojos"], salida["ojos"])

    def test_la_cara_numerada_conserva_recuadro_puntuacion_y_ojos(self):
        cara = cara_cruda()
        salida = nucleo.numerar_caras([cara])[0]
        for clave in ("recuadro", "puntuacion", "ojos"):
            self.assertEqual(salida[clave], cara[clave])
        self.assertEqual(salida["numero"], 1)

    def test_1_la_cara_nace_entera_con_notas_vacia_y_ventana_en_none(self):
        for cara in nucleo.numerar_caras([_con_area(30, 30), _con_area(20, 20)]):
            self.assertEqual(cara["notas"], [])
            self.assertIsNone(cara["ventana"])
            self.assertEqual(set(cara), {"numero", "recuadro", "puntuacion", "ojos", "notas", "ventana"})

    def test_1_cada_cara_tiene_su_propia_lista_de_notas(self):
        a, b = nucleo.numerar_caras([_con_area(30, 30), _con_area(20, 20)])
        a["notas"].append("x")
        self.assertEqual(b["notas"], [])

    def test_numeros_de_1_a_n_sin_huecos(self):
        caras = [_con_area(10 + k, 10) for k in range(7)]
        self.assertEqual(sorted(c["numero"] for c in nucleo.numerar_caras(caras)), list(range(1, 8)))


if __name__ == "__main__":
    unittest.main()
