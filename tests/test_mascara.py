# SPDX-License-Identifier: GPL-3.0-or-later
"""B2 a B5 y B11 a B14, y el crecimiento de B6: la máscara de un ojo.

Se corre desde la raíz del repositorio:
    python3 -m unittest discover -s tests -v
"""
import copy
import random
import unittest

import _ruta  # noqa: F401  (pone src/ y tests/ en la ruta de importación)
from pupila import nucleo


def pegar(ventana, ancho_imagen, alto_imagen):
    """La ventana colocada en una imagen entera de ceros (solo para mirarla en las pruebas)."""
    imagen = [[0.0] * ancho_imagen for _ in range(alto_imagen)]
    for j, fila in enumerate(ventana["filas"]):
        for i, valor in enumerate(fila):
            imagen[ventana["y"] + j][ventana["x"] + i] = valor
    return imagen


def suma(filas):
    return sum(sum(fila) for fila in filas)


def unos(filas):
    return sum(1 for fila in filas for v in fila if v == 1.0)


def vacia(ancho, alto):
    return [[0.0] * ancho for _ in range(alto)]


def rectangulo(x1, y1, x2, y2):
    return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]


def disco_a_fuerza_bruta(filas, radio):
    """Referencia lenta: un píxel vale 1 si hay un 1 a distancia de `radio` o menos."""
    alto, ancho = len(filas), len(filas[0])
    puntos = [(i, j) for j in range(alto) for i in range(ancho) if filas[j][i] > 0]
    salida = vacia(ancho, alto)
    for j in range(alto):
        for i in range(ancho):
            if any((i - p) ** 2 + (j - q) ** 2 <= radio * radio for p, q in puntos):
                salida[j][i] = 1.0
    return salida


class B11_Relleno(unittest.TestCase):
    TRIANGULO = ((0, 0), (10, 0), (0, 10))

    def test_el_triangulo_de_10_en_una_ventana_de_10_son_45_pixeles(self):
        filas = nucleo.rellenar_poligono(self.TRIANGULO, 0, 0, 10, 10)
        self.assertEqual(unos(filas), 45)

    def test_los_pixeles_de_la_diagonal_quedan_fuera(self):
        filas = nucleo.rellenar_poligono(self.TRIANGULO, 0, 0, 10, 10)
        self.assertEqual(filas[0][8], 1.0)
        self.assertEqual(filas[0][9], 0.0)  # su centro (9,5; 0,5) cae sobre la diagonal
        self.assertEqual([int(sum(f)) for f in filas], [9, 8, 7, 6, 5, 4, 3, 2, 1, 0])

    def test_un_rectangulo_de_20_por_10_son_200(self):
        filas = nucleo.rellenar_poligono(rectangulo(10, 20, 30, 30), 10, 20, 20, 10)
        self.assertEqual(unos(filas), 200)
        self.assertEqual(len(filas), 10)
        self.assertTrue(all(len(f) == 20 for f in filas))

    def test_solo_hay_ceros_y_unos_en_floats(self):
        filas = nucleo.rellenar_poligono(self.TRIANGULO, 0, 0, 10, 10)
        self.assertTrue(all(type(v) is float and v in (0.0, 1.0) for f in filas for v in f))

    def test_el_resultado_no_depende_de_donde_este_la_ventana(self):
        movido = [(5, 5), (15, 5), (5, 15)]
        self.assertEqual(nucleo.rellenar_poligono(movido, 5, 5, 10, 10), nucleo.rellenar_poligono(self.TRIANGULO, 0, 0, 10, 10))

    def test_en_una_ventana_mayor_lo_de_fuera_es_cero(self):
        filas = nucleo.rellenar_poligono(self.TRIANGULO, 0, 0, 12, 12)
        self.assertEqual(unos(filas), 45)
        self.assertEqual(sum(filas[10]) + sum(filas[11]), 0)
        self.assertEqual(filas[0][10] + filas[0][11], 0)

    def test_menos_de_3_vertices_es_todo_ceros(self):
        self.assertEqual(nucleo.rellenar_poligono([(0, 0), (5, 5)], 0, 0, 6, 6), vacia(6, 6))
        self.assertEqual(nucleo.rellenar_poligono([], 0, 0, 3, 3), vacia(3, 3))

    def test_un_poligono_fuera_de_la_ventana_es_todo_ceros(self):
        self.assertEqual(nucleo.rellenar_poligono(rectangulo(100, 100, 120, 110), 0, 0, 20, 20), vacia(20, 20))

    def test_un_poligono_que_asoma_solo_rellena_lo_que_cae_dentro(self):
        filas = nucleo.rellenar_poligono(rectangulo(-5, -5, 5, 5), 0, 0, 10, 10)
        self.assertEqual(unos(filas), 25)

    def test_en_vertical_cuenta_el_borde_de_arriba_y_no_el_de_abajo(self):
        # Rectángulo de y 20,5 a 30,5: el centro de la fila 0 (20,5) cae sobre el borde de arriba y cuenta; el de la fila 10 (30,5),
        # sobre el de abajo y no cuenta. Salen 10 filas, no 11.
        filas = nucleo.rellenar_poligono([(10, 20.5), (30, 20.5), (30, 30.5), (10, 30.5)], 10, 20, 20, 12)
        self.assertEqual(sum(filas[0]), 20)
        self.assertEqual(sum(filas[9]), 20)
        self.assertEqual(sum(filas[10]), 0)
        self.assertEqual(unos(filas), 200)

    def test_en_horizontal_cuenta_el_borde_de_la_izquierda_y_no_el_de_la_derecha(self):
        filas = nucleo.rellenar_poligono([(10.5, 20), (30.5, 20), (30.5, 30), (10.5, 30)], 10, 20, 22, 10)
        self.assertEqual(filas[0][0], 1.0)
        self.assertEqual(filas[0][19], 1.0)
        self.assertEqual(filas[0][20], 0.0)
        self.assertEqual(unos(filas), 200)

    def test_la_misma_regla_en_los_dos_ejes_da_la_misma_cuenta_girando_la_figura(self):
        derecho = nucleo.rellenar_poligono([(10, 20.5), (30, 20.5), (30, 30.5), (10, 30.5)], 10, 20, 20, 12)
        tumbado = nucleo.rellenar_poligono([(20.5, 10), (30.5, 10), (30.5, 30), (20.5, 30)], 20, 10, 12, 20)
        self.assertEqual(unos(derecho), unos(tumbado))

    def test_un_triangulo_con_el_vertice_y_la_base_sobre_el_centro_de_una_fila(self):
        # Vértice arriba en y 0,5 (cuenta, pero no cubre ningún píxel) y base en y 5,5 (no cuenta).
        filas = nucleo.rellenar_poligono([(5, 0.5), (10, 5.5), (0, 5.5)], 0, 0, 10, 6)
        self.assertEqual([int(sum(f)) for f in filas], [0, 2, 4, 6, 8, 0])

    def test_un_rombo_de_5_de_radio(self):
        # Rombo (5,0), (10,5), (5,10), (0,5) en 10 × 10. En cada fila el tramo es [xa, xb) con xa = |y−5| y xb = 10 − |y−5|:
        # el borde izquierdo cuenta y el derecho no, como en el triángulo de arriba.
        filas = nucleo.rellenar_poligono([(5, 0), (10, 5), (5, 10), (0, 5)], 0, 0, 10, 10)
        for j in range(10):
            xa = abs(j + 0.5 - 5)
            esperado = [1.0 if xa <= i + 0.5 < 10 - xa else 0.0 for i in range(10)]
            self.assertEqual(filas[j], esperado, j)
        self.assertEqual(unos(filas), 50)


class B12_Ensanchado(unittest.TestCase):
    def test_un_pixel_con_radio_3_es_un_disco_de_29(self):
        filas = vacia(11, 11)
        filas[5][5] = 1.0
        resultado = nucleo.ensanchar(filas, 3)
        self.assertEqual(unos(resultado), 29)
        self.assertEqual(resultado, disco_a_fuerza_bruta(filas, 3))

    def test_radio_0_es_identica_a_la_entrada_y_no_es_la_misma_lista(self):
        filas = vacia(5, 5)
        filas[2][2] = 1.0
        resultado = nucleo.ensanchar(filas, 0)
        self.assertEqual(resultado, filas)
        self.assertIsNot(resultado, filas)
        self.assertIsNot(resultado[2], filas[2])

    def test_la_ventana_no_cambia_de_tamano(self):
        filas = vacia(9, 7)
        filas[3][4] = 1.0
        resultado = nucleo.ensanchar(filas, 2)
        self.assertEqual((len(resultado), len(resultado[0])), (7, 9))

    def test_no_cambia_lo_que_recibe(self):
        filas = vacia(9, 9)
        filas[4][4] = 1.0
        antes = copy.deepcopy(filas)
        nucleo.ensanchar(filas, 3)
        self.assertEqual(filas, antes)

    def test_lo_que_se_sale_de_la_ventana_se_pierde(self):
        filas = vacia(6, 6)
        filas[0][0] = 1.0
        resultado = nucleo.ensanchar(filas, 2)
        self.assertEqual(resultado, disco_a_fuerza_bruta(filas, 2))
        self.assertEqual(unos(resultado), 6)  # (0,0), (1,0), (2,0), (0,1), (1,1), (0,2)

    def test_un_rectangulo_ensanchado_5_son_560(self):
        filas = nucleo.rellenar_poligono(rectangulo(5, 5, 25, 15), 0, 0, 30, 20)
        self.assertEqual(unos(filas), 200)
        resultado = nucleo.ensanchar(vacia(30, 20), 5)  # ventana de ceros: sigue de ceros
        self.assertEqual(unos(resultado), 0)
        grande = nucleo.rellenar_poligono(rectangulo(10, 10, 30, 20), 0, 0, 40, 30)
        self.assertEqual(unos(nucleo.ensanchar(grande, 5)), 560)

    def test_coincide_con_la_referencia_lenta_en_formas_al_azar(self):
        azar = random.Random(7)
        for radio in (1, 2, 4):
            filas = vacia(17, 13)
            for _ in range(9):
                filas[azar.randrange(13)][azar.randrange(17)] = 1.0
            with self.subTest(radio=radio):
                self.assertEqual(nucleo.ensanchar(filas, radio), disco_a_fuerza_bruta(filas, radio))

    def test_un_radio_negativo_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.ensanchar(vacia(3, 3), -1)


class B13_Suavizado(unittest.TestCase):
    def _bloque(self):
        filas = vacia(21, 21)
        for j in range(6, 15):
            for i in range(6, 15):
                filas[j][i] = 1.0
        return filas

    def test_la_suma_se_conserva_y_el_centro_vale_1(self):
        resultado = nucleo.suavizar(self._bloque(), 5)
        self.assertAlmostEqual(suma(resultado), 81.0, delta=1e-9)
        self.assertAlmostEqual(resultado[10][10], 1.0, delta=1e-9)

    def test_ningun_valor_sale_de_0_a_1(self):
        resultado = nucleo.suavizar(self._bloque(), 5)
        self.assertTrue(all(0.0 <= v <= 1.0 for f in resultado for v in f))

    def test_hay_valores_intermedios(self):
        resultado = nucleo.suavizar(self._bloque(), 5)
        self.assertTrue(any(0.0 < v < 1.0 for f in resultado for v in f))

    def test_borde_0_es_identica(self):
        filas = self._bloque()
        resultado = nucleo.suavizar(filas, 0)
        self.assertEqual(resultado, filas)
        self.assertIsNot(resultado, filas)

    def test_un_borde_par_es_como_el_impar_siguiente(self):
        self.assertEqual(nucleo.suavizar(self._bloque(), 4), nucleo.suavizar(self._bloque(), 5))
        self.assertEqual(nucleo.suavizar(self._bloque(), 6), nucleo.suavizar(self._bloque(), 7))

    def test_un_pixel_con_borde_3_se_reparte_en_nueve_novenos(self):
        filas = vacia(5, 5)
        filas[2][2] = 1.0
        resultado = nucleo.suavizar(filas, 3)
        for j in range(5):
            for i in range(5):
                esperado = 1 / 9 if 1 <= i <= 3 and 1 <= j <= 3 else 0.0
                self.assertAlmostEqual(resultado[j][i], esperado, delta=1e-12)

    def test_fuera_de_la_ventana_vale_0(self):
        # Un 1 solo en una ventana de 1 × 5 con borde 3: los valores que salen de la ventana se pierden.
        resultado = nucleo.suavizar([[0.0, 0.0, 1.0, 0.0, 0.0]], 3)
        for i, esperado in enumerate([0.0, 1 / 9, 1 / 9, 1 / 9, 0.0]):
            self.assertAlmostEqual(resultado[0][i], esperado, delta=1e-12)

    def test_una_ventana_mas_pequena_que_el_borde_funciona(self):
        resultado = nucleo.suavizar([[1.0, 1.0, 1.0], [1.0, 1.0, 1.0], [1.0, 1.0, 1.0]], 9)
        self.assertEqual((len(resultado), len(resultado[0])), (3, 3))
        self.assertTrue(all(0.0 <= v <= 1.0 for f in resultado for v in f))
        self.assertAlmostEqual(resultado[1][1], (3 / 9) * (3 / 9), delta=1e-12)

    def test_no_cambia_lo_que_recibe_ni_el_tamano(self):
        filas = self._bloque()
        antes = copy.deepcopy(filas)
        resultado = nucleo.suavizar(filas, 5)
        self.assertEqual(filas, antes)
        self.assertEqual((len(resultado), len(resultado[0])), (21, 21))

    def test_un_borde_negativo_es_un_value_error(self):
        with self.assertRaises(ValueError):
            nucleo.suavizar(vacia(3, 3), -1)


class B13_Lados_recortados(unittest.TestCase):
    """`suavizar(filas, borde, repetir_borde)`: (izquierda, arriba, derecha, abajo). Por defecto ninguno."""

    def _bloque_pegado_a_la_izquierda(self):
        filas = vacia(21, 21)
        for j in range(6, 15):
            for i in range(9):
                filas[j][i] = 1.0
        return filas

    def test_sin_lados_el_borde_se_desvanece(self):
        resultado = nucleo.suavizar(self._bloque_pegado_a_la_izquierda(), 5)
        self.assertAlmostEqual(resultado[10][0], 0.6, delta=1e-12)  # tres de cinco valores caen dentro
        self.assertAlmostEqual(resultado[10][1], 0.8, delta=1e-12)

    def test_repetir_la_izquierda_deja_el_valor_del_borde_en_1(self):
        resultado = nucleo.suavizar(self._bloque_pegado_a_la_izquierda(), 5, (True, False, False, False))
        self.assertAlmostEqual(resultado[10][0], 1.0, delta=1e-12)
        self.assertAlmostEqual(resultado[10][1], 1.0, delta=1e-12)

    def test_cada_lado_repite_solo_el_suyo(self):
        # El mismo bloque pegado a cada lado; solo el lado marcado se repite.
        base = self._bloque_pegado_a_la_izquierda()
        contra_arriba = [list(c) for c in zip(*base)]
        pegados = {
            0: base,                                       # contra la izquierda
            1: contra_arriba,                              # contra arriba
            2: [list(reversed(f)) for f in base],          # contra la derecha
            3: list(reversed(contra_arriba)),              # contra abajo
        }
        centro = {0: (10, 0), 1: (0, 10), 2: (10, 20), 3: (20, 10)}  # (fila, columna) del píxel pegado al borde
        for lado in range(4):
            marcado = tuple(k == lado for k in range(4))
            fila, columna = centro[lado]
            with self.subTest(lado=lado, marcado=True):
                self.assertAlmostEqual(nucleo.suavizar(pegados[lado], 5, marcado)[fila][columna], 1.0, delta=1e-12)
            with self.subTest(lado=lado, marcado=False):
                self.assertAlmostEqual(nucleo.suavizar(pegados[lado], 5)[fila][columna], 0.6, delta=1e-12)
            with self.subTest(lado=lado, otro_lado_marcado=True):
                otro = tuple(k == (lado + 1) % 4 for k in range(4))
                self.assertAlmostEqual(nucleo.suavizar(pegados[lado], 5, otro)[fila][columna], 0.6, delta=1e-12)

    def test_los_cuatro_lados_con_todo_unos_lo_dejan_todo_en_1(self):
        todo = [[1.0] * 8 for _ in range(6)]
        resultado = nucleo.suavizar(todo, 5, (True, True, True, True))
        self.assertTrue(all(abs(v - 1.0) < 1e-12 for f in resultado for v in f))
        sin = nucleo.suavizar(todo, 5)
        self.assertLess(sin[0][0], 1.0)

    def test_un_borde_de_ceros_repetido_sigue_siendo_cero(self):
        filas = vacia(15, 15)
        filas[7][7] = 1.0
        igual = nucleo.suavizar(filas, 3, (True, True, True, True))
        self.assertEqual(igual, nucleo.suavizar(filas, 3))

    def test_borde_0_ignora_los_lados(self):
        filas = self._bloque_pegado_a_la_izquierda()
        self.assertEqual(nucleo.suavizar(filas, 0, (True, True, True, True)), filas)

    def test_no_cambia_lo_que_recibe(self):
        filas = self._bloque_pegado_a_la_izquierda()
        antes = copy.deepcopy(filas)
        nucleo.suavizar(filas, 5, (True, True, True, True))
        self.assertEqual(filas, antes)


class B13_Dibujar_junto_al_borde(unittest.TestCase):
    """`dibujar_ventana` sabe qué lados recortó la imagen y se los dice a `suavizar`."""

    def test_ojo_pegado_a_la_izquierda_conserva_1_en_el_borde(self):
        ventana = nucleo.dibujar_ventana(rectangulo(0, 20, 20, 30), 64, 48, 0, 0.2)
        imagen = pegar(ventana, 64, 48)
        self.assertAlmostEqual(imagen[25][0], 1.0, delta=1e-9)

    def test_ojo_pegado_arriba_derecha_y_abajo(self):
        casos = [
            (rectangulo(20, 0, 40, 10), (0, 30)),
            (rectangulo(44, 20, 64, 30), (25, 63)),
            (rectangulo(20, 38, 40, 48), (47, 30)),
        ]
        for puntos, (fila, columna) in casos:
            with self.subTest(puntos=puntos):
                imagen = pegar(nucleo.dibujar_ventana(puntos, 64, 48, 0, 0.2), 64, 48)
                self.assertAlmostEqual(imagen[fila][columna], 1.0, delta=1e-9)

    def test_un_ojo_que_asoma_por_el_borde_tambien_lo_conserva(self):
        ventana = nucleo.dibujar_ventana(rectangulo(-10, 20, 10, 30), 64, 48, 0, 0.2)
        imagen = pegar(ventana, 64, 48)
        self.assertAlmostEqual(imagen[25][0], 1.0, delta=1e-9)

    def test_un_ojo_que_ocupa_toda_la_imagen_queda_todo_a_1(self):
        ventana = nucleo.dibujar_ventana(rectangulo(0, 0, 20, 20), 20, 20, 0, 0.2)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (0, 0, 20, 20))
        self.assertTrue(all(abs(v - 1.0) < 1e-9 for f in ventana["filas"] for v in f))

    def test_un_ojo_lejos_del_borde_sigue_desvaneciendose_en_su_ventana(self):
        # Nada recortado: la ventana crece 2 por lado y el borde de la ventana vale menos de 1.
        ventana = nucleo.dibujar_ventana(rectangulo(10, 20, 30, 30), 64, 48, 0, 0.2)
        self.assertLess(ventana["filas"][0][0], 0.1)
        self.assertLess(ventana["filas"][5][0], 1.0)

    def test_solo_el_lado_recortado_repite_el_borde(self):
        # Pegado a la izquierda y no arriba: el píxel de la esquina de arriba a la izquierda del rectángulo vale 0,6.
        ventana = nucleo.dibujar_ventana(rectangulo(0, 20, 20, 30), 64, 48, 0, 0.2)
        imagen = pegar(ventana, 64, 48)
        self.assertAlmostEqual(imagen[20][0], 0.6, delta=1e-9)


class B14_Union_de_ventanas(unittest.TestCase):
    def _a(self):
        return {"x": 0, "y": 0, "ancho": 2, "alto": 2, "filas": [[1.0, 0.5], [0.25, 1.0]]}

    def _b(self):
        return {"x": 5, "y": 4, "ancho": 3, "alto": 1, "filas": [[0.7, 0.8, 0.9]]}

    def test_dos_ventanas_que_no_se_tocan_dan_una_que_las_contiene(self):
        union = nucleo.unir_ventanas([self._a(), self._b()])
        self.assertEqual((union["x"], union["y"], union["ancho"], union["alto"]), (0, 0, 8, 5))
        imagen = pegar(union, 8, 5)
        self.assertEqual(imagen[0][:2], [1.0, 0.5])
        self.assertEqual(imagen[1][:2], [0.25, 1.0])
        self.assertEqual(imagen[4][5:8], [0.7, 0.8, 0.9])
        self.assertEqual(suma(imagen), 1.0 + 0.5 + 0.25 + 1.0 + 0.7 + 0.8 + 0.9)  # ceros entre las dos

    def test_dos_que_se_pisan_dan_el_maximo_punto_a_punto(self):
        a = {"x": 0, "y": 0, "ancho": 3, "alto": 3, "filas": [[0.3] * 3 for _ in range(3)]}
        b = {"x": 1, "y": 1, "ancho": 3, "alto": 3, "filas": [[0.6, 0.6, 0.1], [0.6, 0.1, 0.6], [0.1, 0.6, 0.6]]}
        union = nucleo.unir_ventanas([a, b])
        self.assertEqual((union["x"], union["y"], union["ancho"], union["alto"]), (0, 0, 4, 4))
        self.assertEqual(union["filas"], [
            [0.3, 0.3, 0.3, 0.0],
            [0.3, 0.6, 0.6, 0.1],
            [0.3, 0.6, 0.3, 0.6],
            [0.0, 0.1, 0.6, 0.6],
        ])

    def test_una_none_entre_ellas_se_ignora(self):
        self.assertEqual(nucleo.unir_ventanas([self._a(), None, self._b()]), nucleo.unir_ventanas([self._a(), self._b()]))

    def test_todas_none_o_ninguna_dan_none(self):
        self.assertIsNone(nucleo.unir_ventanas([None, None]))
        self.assertIsNone(nucleo.unir_ventanas([]))

    def test_una_sola_ventana_es_una_copia(self):
        a = self._a()
        copia = nucleo.unir_ventanas([a])
        self.assertEqual(copia, a)
        self.assertIsNot(copia["filas"], a["filas"])
        self.assertIsNot(copia["filas"][0], a["filas"][0])

    def test_no_cambia_lo_que_recibe(self):
        a, b = self._a(), self._b()
        antes = copy.deepcopy([a, b])
        nucleo.unir_ventanas([a, b])
        self.assertEqual([a, b], antes)

    def test_el_orden_no_cambia_el_resultado(self):
        self.assertEqual(nucleo.unir_ventanas([self._a(), self._b()]), nucleo.unir_ventanas([self._b(), self._a()]))


class B2_Rectangulo_exacto(unittest.TestCase):
    """Un rectángulo de 20 × 10 en una imagen de 64 × 48, sin margen ni suavizado."""
    PUNTOS = rectangulo(10, 20, 30, 30)

    def test_unos_exactamente_dentro_del_rectangulo_y_ceros_fuera(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0)
        imagen = pegar(ventana, 64, 48)
        for j in range(48):
            for i in range(64):
                esperado = 1.0 if 10 <= i < 30 and 20 <= j < 30 else 0.0
                self.assertEqual(imagen[j][i], esperado, (i, j))

    def test_la_ventana_mide_justo_la_caja(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (10, 20, 20, 10))
        self.assertEqual(set(ventana), {"x", "y", "ancho", "alto", "filas"})

    def test_filas_tiene_alto_listas_de_ancho_valores(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0.25, 0.2)
        self.assertEqual(len(ventana["filas"]), ventana["alto"])
        self.assertTrue(all(len(f) == ventana["ancho"] for f in ventana["filas"]))
        self.assertTrue(all(type(v) is int for v in (ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"])))

    def test_un_contorno_con_puntos_de_mas_da_lo_mismo_que_su_casco(self):
        con_interiores = self.PUNTOS + [(15, 25), (20, 22.5), (12, 28)]
        self.assertEqual(nucleo.dibujar_ventana(con_interiores, 64, 48, 0, 0), nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0))

    def test_no_cambia_lo_que_recibe(self):
        puntos = list(self.PUNTOS)
        nucleo.dibujar_ventana(puntos, 64, 48, 0.25, 0.2)
        self.assertEqual(puntos, self.PUNTOS)


class B3_Margen(unittest.TestCase):
    PUNTOS = rectangulo(10, 20, 30, 30)

    def test_con_margen_0_25_y_suavizado_0_la_ventana_crece_5_por_lado(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0.25, 0)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (5, 15, 30, 20))

    def test_la_mascara_es_el_rectangulo_ensanchado_con_un_disco_de_radio_5(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0.25, 0)
        filas = ventana["filas"]
        self.assertEqual(unos(filas), 560)
        self.assertEqual(sum(filas[0]), 20)  # la fila de arriba solo tiene el ancho del rectángulo
        self.assertEqual(filas[0][:5] + filas[0][25:], [0.0] * 10)
        self.assertEqual(sum(filas[10]), 30)  # la del medio, ancho completo
        self.assertTrue(all(v in (0.0, 1.0) for f in filas for v in f))

    def test_crece_lo_mismo_que_dice_recuadro_con_margen(self):
        caja = nucleo.caja_de_puntos(self.PUNTOS)
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0.25, 0)
        x1, y1, x2, y2 = nucleo.recuadro_con_margen(caja, 0.25, 64, 48)
        self.assertEqual((ventana["x"], ventana["y"], ventana["x"] + ventana["ancho"], ventana["y"] + ventana["alto"]), (x1, y1, x2, y2))

    def test_el_radio_sale_del_ancho_del_ojo(self):
        # Un ojo de 40 de ancho con margen 0,25 crece 10 por lado, no 5.
        ventana = nucleo.dibujar_ventana(rectangulo(30, 20, 70, 30), 200, 100, 0.25, 0)
        self.assertEqual((ventana["x"], ventana["ancho"]), (20, 60))


class B4_Borde(unittest.TestCase):
    def test_pegado_al_borde_con_margen_1_se_recorta_a_la_imagen(self):
        ventana = nucleo.dibujar_ventana(rectangulo(2, 3, 22, 13), 30, 20, 1, 0)
        self.assertGreaterEqual(ventana["x"], 0)
        self.assertGreaterEqual(ventana["y"], 0)
        self.assertLessEqual(ventana["x"] + ventana["ancho"], 30)
        self.assertLessEqual(ventana["y"] + ventana["alto"], 20)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (0, 0, 30, 20))
        self.assertEqual(len(ventana["filas"]), 20)
        self.assertTrue(all(len(f) == 30 for f in ventana["filas"]))

    def test_la_ventana_recortada_coincide_con_el_recuadro_con_margen(self):
        puntos = rectangulo(2, 3, 22, 13)
        ventana = nucleo.dibujar_ventana(puntos, 30, 20, 1, 0)
        x1, y1, x2, y2 = nucleo.recuadro_con_margen(nucleo.caja_de_puntos(puntos), 1, 30, 20)
        self.assertEqual((ventana["x"], ventana["y"], ventana["x"] + ventana["ancho"], ventana["y"] + ventana["alto"]), (x1, y1, x2, y2))

    def test_pegado_al_borde_derecho_e_inferior_tambien(self):
        ventana = nucleo.dibujar_ventana(rectangulo(40, 30, 62, 46), 64, 48, 1, 0)
        self.assertEqual(ventana["x"] + ventana["ancho"], 64)
        self.assertEqual(ventana["y"] + ventana["alto"], 48)

    def test_el_ojo_que_asoma_por_el_borde_se_dibuja_solo_en_lo_que_cae_dentro(self):
        ventana = nucleo.dibujar_ventana(rectangulo(-10, 5, 10, 15), 64, 48, 0, 0)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (0, 5, 10, 10))
        self.assertEqual(unos(ventana["filas"]), 100)

    def test_un_ojo_entero_fuera_de_la_imagen_da_none(self):
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(100, 100, 120, 110), 64, 48, 0, 0))
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(-30, 5, -10, 15), 64, 48, 0, 0))

    def test_un_ojo_que_solo_toca_el_borde_desde_fuera_tambien_da_none(self):
        # Sin ni un píxel dentro: la ventana mediría 0.
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(-20, 5, 0, 15), 64, 48, 0, 0))
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(64, 5, 84, 15), 64, 48, 0, 0))
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(5, -20, 25, 0), 64, 48, 0, 0))
        self.assertIsNone(nucleo.dibujar_ventana(rectangulo(5, 48, 25, 68), 64, 48, 0, 0))

    def test_sin_indices_negativos_ni_error_con_margen_y_suavizado_grandes(self):
        ventana = nucleo.dibujar_ventana(rectangulo(0, 0, 8, 6), 10, 10, 1, 1)
        self.assertTrue(all(0.0 <= v <= 1.0 for f in ventana["filas"] for v in f))
        self.assertGreaterEqual(ventana["x"], 0)


class B5_Suavizado_de_la_ventana(unittest.TestCase):
    PUNTOS = rectangulo(10, 20, 30, 30)

    def test_suavizado_0_solo_da_0_y_1(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0.25, 0)
        self.assertTrue(all(v in (0.0, 1.0) for f in ventana["filas"] for v in f))

    def test_suavizado_0_2_da_valores_intermedios_dentro_de_0_a_1_y_el_centro_vale_1(self):
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0.2)
        valores = [v for f in ventana["filas"] for v in f]
        self.assertTrue(any(0.0 < v < 1.0 for v in valores))
        self.assertTrue(all(0.0 <= v <= 1.0 for v in valores))
        imagen = pegar(ventana, 64, 48)
        self.assertAlmostEqual(imagen[25][20], 1.0, delta=1e-9)

    def test_el_suavizado_ensancha_la_ventana_la_mitad_del_borde_por_lado(self):
        # Ancho 20 × 0,2 = 4 px de borde: 2 por lado.
        ventana = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0.2)
        self.assertEqual((ventana["x"], ventana["y"], ventana["ancho"], ventana["alto"]), (8, 18, 24, 14))

    def test_el_borde_no_pasa_de_99_px(self):
        # Un ojo de 200 de ancho con suavizado 1 pediría 200 px de borde: se queda en 99, 49 por lado.
        ventana = nucleo.dibujar_ventana(rectangulo(400, 200, 600, 210), 1000, 500, 0, 1)
        self.assertEqual((ventana["ancho"], ventana["alto"]), (200 + 98, 10 + 98))

    def test_la_suma_se_conserva_cuando_el_ojo_cae_lejos_del_borde(self):
        sin = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0)
        con = nucleo.dibujar_ventana(self.PUNTOS, 64, 48, 0, 0.2)
        self.assertAlmostEqual(suma(con["filas"]), suma(sin["filas"]), delta=1e-9)


if __name__ == "__main__":
    unittest.main()
