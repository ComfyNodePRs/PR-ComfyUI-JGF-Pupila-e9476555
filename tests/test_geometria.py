# SPDX-License-Identifier: GPL-3.0-or-later
"""B1, B6, B7, B8, C14 y E16: redondeo, área, IoU, recuadros, casco, contorno y ojo aproximado.

Se corre desde la raíz del repositorio:
    python3 -m unittest discover -s tests -v
"""
import math
import unittest

import _ruta  # noqa: F401  (pone src/ y tests/ en la ruta de importación)
from pupila import nucleo


def _area_con_signo(vertices):
    """Fórmula del cordón: positiva si los vértices giran a la izquierda (sentido antihorario con y hacia arriba)."""
    total = 0.0
    for (x1, y1), (x2, y2) in zip(vertices, vertices[1:] + vertices[:1]):
        total += x1 * y2 - x2 * y1
    return total / 2


class C14_Redondeo(unittest.TestCase):
    def test_la_mitad_va_hacia_arriba(self):
        self.assertEqual(nucleo.redondear_entero(100.5), 101)
        self.assertEqual(nucleo.redondear_entero(101.5), 102)
        self.assertEqual(nucleo.redondear_entero(0.5), 1)

    def test_lo_que_no_es_la_mitad_va_al_mas_cercano(self):
        self.assertEqual(nucleo.redondear_entero(100.49), 100)
        self.assertEqual(nucleo.redondear_entero(100.51), 101)
        self.assertEqual(nucleo.redondear_entero(0), 0)
        self.assertEqual(nucleo.redondear_entero(7), 7)

    def test_no_es_el_round_de_python(self):
        # round(100.5) es 100 (la mitad va al par). Si alguien usa round, esta prueba falla.
        self.assertNotEqual(round(100.5), nucleo.redondear_entero(100.5))
        self.assertEqual(nucleo.redondear_entero(100.5), 101)

    def test_devuelve_un_entero(self):
        self.assertIs(type(nucleo.redondear_entero(3.7)), int)

    def test_un_valor_no_finito_es_un_value_error(self):
        for valor in (math.nan, math.inf, -math.inf):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                nucleo.redondear_entero(valor)

    def test_el_area_de_100_5_por_10_es_101_por_10(self):
        self.assertEqual(nucleo.area_redondeada((0, 0, 100.5, 10)), 1010)

    def test_el_area_redondea_el_ancho_y_el_alto_no_las_coordenadas(self):
        # Mismo tamaño en sitios distintos: la misma área.
        self.assertEqual(nucleo.area_redondeada((0.25, 0, 100.75, 10)), 1010)
        self.assertEqual(nucleo.area_redondeada((1000, 500, 1100.5, 510)), 1010)

    def test_un_recuadro_de_0_3_de_ancho_tiene_area_0(self):
        self.assertEqual(nucleo.area_redondeada((0, 0, 0.3, 10)), 0)

    def test_un_recuadro_invertido_tiene_area_0(self):
        self.assertEqual(nucleo.area_redondeada((10, 10, 0, 0)), 0)
        self.assertEqual(nucleo.area_redondeada((10, 0, 0, 10)), 0)

    def test_el_area_es_un_entero(self):
        self.assertIs(type(nucleo.area_redondeada((0, 0, 3.4, 2.2))), int)


class C15_El_bool_no_es_un_numero(unittest.TestCase):
    def test_es_finito_rechaza_true_y_false(self):
        self.assertIs(nucleo._es_finito(True), False)
        self.assertIs(nucleo._es_finito(False), False)

    def test_es_finito_sigue_aceptando_enteros_y_floats_finitos(self):
        for valor in (0, 1, -3, 2.5, 0.0, 1e300):
            with self.subTest(valor=valor):
                self.assertIs(nucleo._es_finito(valor), True)

    def test_es_finito_sigue_rechazando_lo_que_no_es_un_numero_o_no_es_finito(self):
        for valor in (math.nan, math.inf, -math.inf, "3", None, [1]):
            with self.subTest(valor=valor):
                self.assertIs(nucleo._es_finito(valor), False)

    def test_redondear_entero_rechaza_un_bool(self):
        for valor in (True, False):
            with self.subTest(valor=valor), self.assertRaises(ValueError):
                nucleo.redondear_entero(valor)

    def test_un_punto_con_bool_es_un_value_error_en_caja_y_en_contorno(self):
        with self.assertRaises(ValueError):
            nucleo.caja_de_puntos([(0.0, 0.0), (True, 1.0)])
        with self.assertRaises(ValueError):
            nucleo.contorno_valido([(0, 0), (10, 0), (0, True)])

    def test_la_distancia_entre_ojos_no_puede_ser_un_bool(self):
        with self.assertRaises(ValueError):
            nucleo.ojo_aproximado((0, 0), True)


class E16_Iou(unittest.TestCase):
    def test_tres_ejemplos_con_su_cuenta(self):
        uno = nucleo.iou((100, 100, 300, 400), (200, 150, 400, 450))
        dos = nucleo.iou((100, 100, 500, 600), (200, 200, 300, 300))
        tres = nucleo.iou((100, 100, 300, 400), (108, 96, 306, 396))
        self.assertEqual(round(uno, 2), 0.26)
        self.assertEqual(round(dos, 2), 0.05)
        self.assertEqual(round(tres, 2), 0.91)
        self.assertAlmostEqual(uno, 25000 / 95000)
        self.assertAlmostEqual(dos, 10000 / 200000)
        self.assertAlmostEqual(tres, 56832 / 62568)

    def test_sin_interseccion_es_0(self):
        self.assertEqual(nucleo.iou((0, 0, 10, 10), (20, 20, 30, 30)), 0.0)

    def test_dos_recuadros_que_solo_se_tocan_por_un_borde_dan_0(self):
        self.assertEqual(nucleo.iou((0, 0, 10, 10), (10, 0, 20, 10)), 0.0)

    def test_identicos_es_1(self):
        self.assertEqual(nucleo.iou((5, 5, 50, 80), (5, 5, 50, 80)), 1.0)

    def test_es_simetrica(self):
        a, b = (100, 100, 300, 400), (200, 150, 400, 450)
        self.assertEqual(nucleo.iou(a, b), nucleo.iou(b, a))

    def test_redondea_las_cuatro_coordenadas_con_la_mitad_hacia_arriba(self):
        # 107,6 -> 108, 95,5 -> 96, 306,4 -> 306, 396,4 -> 396: el tercer ejemplo de arriba.
        self.assertAlmostEqual(nucleo.iou((100, 100, 300, 400), (107.6, 95.5, 306.4, 396.4)), 56832 / 62568)

    def test_un_recuadro_de_area_0_despues_de_redondear_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.iou((0.6, 0, 1.4, 5), (0, 0, 10, 10))  # va de 1 a 1
        with self.assertRaises(ValueError):
            nucleo.iou((0, 0, 10, 10), (3, 3, 3, 9))
        with self.assertRaises(ValueError):
            nucleo.iou((0, 0.6, 10, 1.4), (0, 0, 10, 10))  # el alto va de 1 a 1
        with self.assertRaises(ValueError):
            nucleo.iou((0, 0, 10, 10), (0, 0.6, 10, 1.4))
        with self.assertRaises(ValueError):
            nucleo.iou((0, 0, 0, 0), (0, 0, 0, 0))

    def test_el_error_dice_area_0(self):
        with self.assertRaises(ValueError) as contexto:
            nucleo.iou((0.6, 0, 1.4, 5), (0, 0, 10, 10))
        self.assertIn("recuadro de área 0", str(contexto.exception))

    def test_un_recuadro_invertido_tambien_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.iou((10, 10, 0, 0), (0, 0, 10, 10))


class B6_Recuadros(unittest.TestCase):
    PUNTOS = ((10.3, 15.0), (29.2, 12.0), (20.0, 10.1), (25.0, 19.9))

    def test_el_recuadro_baja_el_minimo_y_sube_el_maximo(self):
        self.assertEqual(nucleo.caja_de_puntos(self.PUNTOS), (10, 10, 30, 20))

    def test_el_recuadro_es_de_enteros(self):
        caja = nucleo.caja_de_puntos(self.PUNTOS)
        self.assertTrue(all(type(v) is int for v in caja))

    def test_el_recuadro_siempre_contiene_los_puntos(self):
        puntos = [(1.2, 3.8), (-4.5, 0.1), (7.0, -2.3)]
        x1, y1, x2, y2 = nucleo.caja_de_puntos(puntos)
        for x, y in puntos:
            self.assertTrue(x1 <= x <= x2 and y1 <= y <= y2)
        self.assertEqual((x1, y1, x2, y2), (-5, -3, 7, 4))

    def test_el_centro(self):
        self.assertEqual(nucleo.centro_del_recuadro((10, 10, 30, 20)), (20, 15))
        self.assertEqual(nucleo.centro_del_recuadro((0, 0, 5, 3)), (2.5, 1.5))

    def test_con_margen_0_25_y_ancho_20_el_radio_es_5(self):
        self.assertEqual(nucleo.recuadro_con_margen((10, 10, 30, 20), 0.25, 100, 100), (5, 5, 35, 25))

    def test_con_margen_0_es_el_mismo_recuadro(self):
        self.assertEqual(nucleo.recuadro_con_margen((10, 10, 30, 20), 0, 100, 100), (10, 10, 30, 20))

    def test_el_radio_sale_del_lado_mayor_y_no_del_menor(self):
        # Lado mayor 10 (el alto): radio = 2,5 -> 3, no 1,25 -> 1.
        self.assertEqual(nucleo.recuadro_con_margen((10, 10, 14, 20), 0.25, 100, 100), (7, 7, 17, 23))

    def test_pegado_al_borde_se_recorta_a_la_imagen(self):
        self.assertEqual(nucleo.recuadro_con_margen((0, 0, 20, 10), 0.25, 100, 100), (0, 0, 25, 15))
        self.assertEqual(nucleo.recuadro_con_margen((10, 10, 30, 20), 1, 35, 22), (0, 0, 35, 22))

    def test_el_recuadro_con_margen_es_de_enteros(self):
        resultado = nucleo.recuadro_con_margen((10, 10, 30, 20), 0.25, 100, 100)
        self.assertTrue(all(type(v) is int for v in resultado))

    def test_un_punto_no_finito_es_un_value_error(self):
        for punto in ((math.nan, 1.0), (1.0, math.nan), (math.inf, 1.0), (1.0, -math.inf)):
            with self.subTest(punto=punto), self.assertRaises(ValueError):
                nucleo.caja_de_puntos([(0.0, 0.0), punto])

    def test_una_lista_de_puntos_vacia_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.caja_de_puntos([])

    def test_puntos_alineados_en_x_dan_recuadro_de_ancho_0(self):
        # Con puntos alineados un lado puede medir 0; por eso ese recuadro sale después como `None` en los datos.
        self.assertEqual(nucleo.caja_de_puntos([(10.0, 5.2), (10.0, 8.9), (10.0, 7.0)]), (10, 5, 10, 9))

    def test_diez_puntos_iguales_y_enteros_dan_0_por_0(self):
        self.assertEqual(nucleo.caja_de_puntos([(10.0, 10.0)] * 10), (10, 10, 10, 10))


class B1_Casco(unittest.TestCase):
    # Un ojo de seis esquinas, un punto en mitad de un lado y tres puntos dentro.
    OJO = ((0, 2), (3, 0), (5, 0), (7, 0), (10, 2), (7, 4), (3, 4), (5, 2), (4, 1), (6, 3))

    def test_diez_puntos_dan_el_casco_esperado(self):
        self.assertEqual(nucleo.casco_convexo(self.OJO), [(0, 2), (3, 0), (7, 0), (10, 2), (7, 4), (3, 4)])

    def test_el_punto_en_mitad_de_un_lado_no_es_vertice(self):
        self.assertNotIn((5, 0), nucleo.casco_convexo(self.OJO))

    def test_los_puntos_interiores_no_aparecen(self):
        casco = nucleo.casco_convexo(self.OJO)
        for interior in ((5, 2), (4, 1), (6, 3)):
            self.assertNotIn(interior, casco)

    def test_gira_a_la_izquierda_y_no_repite_el_primero(self):
        casco = nucleo.casco_convexo(self.OJO)
        self.assertGreater(_area_con_signo(casco), 0)
        self.assertEqual(len(casco), len(set(casco)))

    def test_el_orden_de_entrada_no_cambia_el_casco(self):
        self.assertEqual(nucleo.casco_convexo(list(reversed(self.OJO))), nucleo.casco_convexo(self.OJO))

    def test_un_solo_punto_es_ese_punto(self):
        self.assertEqual(nucleo.casco_convexo([(3, 4)]), [(3, 4)])

    def test_dos_puntos_se_devuelven_tal_cual(self):
        self.assertEqual(nucleo.casco_convexo([(5, 5), (1, 1)]), [(1, 1), (5, 5)])

    def test_los_repetidos_se_quitan(self):
        self.assertEqual(nucleo.casco_convexo([(1, 1), (1, 1), (4, 1), (4, 1), (1, 3)]), [(1, 1), (4, 1), (1, 3)])

    def test_todos_alineados_dan_los_dos_extremos(self):
        self.assertEqual(nucleo.casco_convexo([(0, 0), (1, 1), (2, 2), (3, 3), (1.5, 1.5)]), [(0, 0), (3, 3)])

    def test_una_lista_vacia_da_una_lista_vacia(self):
        self.assertEqual(nucleo.casco_convexo([]), [])

    def test_no_cambia_lo_que_recibe(self):
        entrada = list(self.OJO)
        nucleo.casco_convexo(entrada)
        self.assertEqual(tuple(entrada), self.OJO)


class B7_Contorno(unittest.TestCase):
    def test_tres_puntos_alineados_son_un_contorno_invalido_sin_excepcion(self):
        self.assertFalse(nucleo.contorno_valido([(0, 0), (1, 1), (2, 2)]))

    def test_diez_puntos_iguales_son_invalidos(self):
        self.assertFalse(nucleo.contorno_valido([(4.0, 4.0)] * 10))

    def test_todos_con_la_misma_x_son_invalidos(self):
        self.assertFalse(nucleo.contorno_valido([(10.0, float(y)) for y in range(10)]))

    def test_menos_de_tres_puntos_distintos_son_invalidos(self):
        self.assertFalse(nucleo.contorno_valido([(0, 0), (5, 5)]))
        self.assertFalse(nucleo.contorno_valido([(0, 0), (0, 0), (5, 5), (5, 5)]))

    def test_un_triangulo_es_valido(self):
        self.assertTrue(nucleo.contorno_valido([(0, 0), (10, 0), (0, 10)]))

    def test_un_ojo_de_verdad_es_valido(self):
        self.assertTrue(nucleo.contorno_valido(B1_Casco.OJO))

    def test_devuelve_un_bool(self):
        self.assertIs(nucleo.contorno_valido([(0, 0), (10, 0), (0, 10)]), True)
        self.assertIs(nucleo.contorno_valido([(0, 0), (1, 1), (2, 2)]), False)

    def test_un_punto_no_finito_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.contorno_valido([(0, 0), (10, 0), (math.nan, 10)])
        with self.assertRaises(ValueError):
            nucleo.contorno_valido([(0, 0), (10, 0), (0, math.inf)])


class B8_Ojo_aproximado(unittest.TestCase):
    def setUp(self):
        self.ovalo = nucleo.ojo_aproximado((100, 50), 60)

    def test_son_16_vertices(self):
        self.assertEqual(len(self.ovalo), 16)

    def test_esta_centrado_en_el_centro(self):
        self.assertAlmostEqual(sum(x for x, _ in self.ovalo) / 16, 100)
        self.assertAlmostEqual(sum(y for _, y in self.ovalo) / 16, 50)

    def test_mide_18_de_ancho_y_8_1_de_alto(self):
        xs = [x for x, _ in self.ovalo]
        ys = [y for _, y in self.ovalo]
        self.assertAlmostEqual(max(xs) - min(xs), 18.0)
        self.assertAlmostEqual(max(ys) - min(ys), 8.1)

    def test_el_primer_vertice_esta_a_la_derecha_del_centro(self):
        x, y = self.ovalo[0]
        self.assertAlmostEqual(x, 109.0)
        self.assertAlmostEqual(y, 50.0)

    def test_el_cuarto_vertice_esta_debajo_del_centro(self):
        x, y = self.ovalo[4]
        self.assertAlmostEqual(x, 100.0)
        self.assertAlmostEqual(y, 50.0 + 4.05)

    def test_los_vertices_son_distintos_y_forman_un_contorno_valido(self):
        self.assertEqual(len(set(self.ovalo)), 16)
        self.assertTrue(nucleo.contorno_valido(self.ovalo))

    def test_el_ancho_crece_con_la_distancia(self):
        otro = nucleo.ojo_aproximado((0, 0), 120)
        self.assertAlmostEqual(max(x for x, _ in otro) - min(x for x, _ in otro), 36.0)

    def test_una_distancia_0_o_negativa_es_un_value_error(self):
        for distancia in (0, -5):
            with self.subTest(distancia=distancia), self.assertRaises(ValueError):
                nucleo.ojo_aproximado((100, 50), distancia)


if __name__ == "__main__":
    unittest.main()
