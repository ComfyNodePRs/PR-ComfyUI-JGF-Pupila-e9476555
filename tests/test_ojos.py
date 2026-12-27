# SPDX-License-Identifier: GPL-3.0-or-later
"""C8 a C11, C13, E3, E4, E6, E8, E9, E14, E17, E18, E20, H1 y H7: preparar, calificar y nombrar los ojos."""
import copy
import json
import unittest

import _ruta  # noqa: F401
from _fabrica import (
    ajustes,
    cara_con_ojos,
    cara_cruda,
    cara_del_ejemplo,
    cara_sencilla,
    con_estado,
    contorno,
    detector_falso,
    imagen,
    mandos,
    ojo_crudo,
    ojo_solo_centro,
)
from pupila import nucleo


class Preparar_ojos(unittest.TestCase):
    def test_un_ojo_con_contorno_trae_recuadro_centro_ancho_y_valido(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60, 20), ojo_crudo(310, 250, 62, 22)])
        ojo = cara["ojos"][0]
        self.assertTrue(ojo["valido"])
        self.assertFalse(ojo["aproximado"])
        self.assertEqual(ojo["recuadro"], nucleo.caja_de_puntos(ojo["contorno"]))
        self.assertEqual(ojo["centro"], nucleo.centro_del_recuadro(ojo["recuadro"]))
        x1, y1, x2, y2 = ojo["recuadro"]
        self.assertEqual(ojo["ancho"], max(x2 - x1, y2 - y1))

    def test_los_campos_de_estado_empiezan_sin_decidir(self):
        for ojo in cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)])["ojos"]:
            self.assertIsNone(ojo["usable"])
            self.assertIsNone(ojo["motivo"])
            self.assertIsNone(ojo["detalle"])
            self.assertIs(ojo["dudoso"], False)
            self.assertIsNone(ojo["nombre"])

    def test_el_ojo_que_trae_los_dos_manda_el_centro_del_detector_y_el_contorno_da_el_recuadro(self):
        crudo = ojo_crudo(190, 250, 60)
        crudo["centro"] = (999.0, 999.0)
        ojo = cara_con_ojos([crudo, ojo_crudo(310, 250, 60)])["ojos"][0]
        self.assertEqual(ojo["centro"], (999.0, 999.0))
        self.assertAlmostEqual(nucleo.centro_del_recuadro(ojo["recuadro"])[0], 190, delta=1)
        self.assertFalse(ojo["aproximado"])

    def test_E20_un_ojo_solo_con_centro_sale_aproximado_con_su_ovalo(self):
        ojos = cara_con_ojos([ojo_solo_centro(190.0, 250.0), ojo_crudo(310, 250, 60, 20)])["ojos"]
        aprox, otro = ojos
        self.assertTrue(aprox["aproximado"])
        self.assertTrue(aprox["valido"])
        distancia = 120.0
        self.assertEqual(aprox["contorno"], nucleo.ojo_aproximado((190.0, 250.0), distancia))
        self.assertEqual(len(aprox["contorno"]), 16)
        self.assertFalse(otro["aproximado"])
        self.assertEqual(aprox["recuadro"], nucleo.caja_de_puntos(aprox["contorno"]))

    def test_2_el_ojo_aproximado_conserva_el_centro_que_dio_el_detector(self):
        # Con 190,3 el recuadro redondeado hacia fuera tiene otro centro: manda el dado.
        ojos = cara_con_ojos([ojo_solo_centro(190.3, 250.3), ojo_crudo(310, 250, 60, 20)])["ojos"]
        self.assertEqual(ojos[0]["centro"], (190.3, 250.3))
        self.assertNotEqual(nucleo.centro_del_recuadro(ojos[0]["recuadro"]), (190.3, 250.3))

    def test_2_el_centro_del_recuadro_solo_se_usa_cuando_no_hay_otro(self):
        ojo = cara_con_ojos([ojo_crudo(190.3, 250.3, 60, 20), ojo_crudo(310, 250, 60, 20)])["ojos"][0]
        self.assertEqual(ojo["centro"], nucleo.centro_del_recuadro(ojo["recuadro"]))

    def test_dos_ojos_solo_con_centro_los_dos_aproximados(self):
        ojos = cara_con_ojos([ojo_solo_centro(190.0, 250.0), ojo_solo_centro(310.0, 250.0)])["ojos"]
        self.assertTrue(all(o["aproximado"] and o["valido"] for o in ojos))

    def test_la_distancia_sale_de_los_centros_aunque_uno_venga_de_contorno(self):
        ojos = cara_con_ojos([ojo_solo_centro(100.0, 200.0), ojo_crudo(160, 280, 30)])["ojos"]
        distancia = ((160 - 100.0) ** 2 + (280 - 200.0) ** 2) ** 0.5
        esperado = nucleo.ojo_aproximado((100.0, 200.0), distancia)
        for (x, y), (ex, ey) in zip(ojos[0]["contorno"], esperado):
            self.assertAlmostEqual(x, ex, delta=0.01)
            self.assertAlmostEqual(y, ey, delta=0.01)

    def test_E4_contorno_de_puntos_alineados_sale_invalido_pero_con_recuadro_y_centro(self):
        alineado = {"contorno": [(10 + 5 * k, 50.0) for k in range(8)], "centro": None}
        ojo = cara_con_ojos([alineado, ojo_crudo(310, 250, 60)])["ojos"][0]
        self.assertFalse(ojo["valido"])
        self.assertIsNotNone(ojo["recuadro"])
        self.assertIsNotNone(ojo["centro"])

    def test_C11_dos_centros_a_menos_de_001_px_los_dos_invalidos(self):
        for crudos in ([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.005)],
                       [ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.0)],
                       [ojo_crudo(200, 250, 60), ojo_crudo(200, 250, 60)]):
            with self.subTest(crudos=crudos):
                ojos = cara_con_ojos(crudos)["ojos"]
                self.assertFalse(ojos[0]["valido"])
                self.assertFalse(ojos[1]["valido"])

    def test_C11_los_ojos_de_centros_iguales_no_se_aproximan(self):
        for ojo in cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.0)])["ojos"]:
            self.assertFalse(ojo["valido"])
            self.assertFalse(ojo["aproximado"])
            self.assertEqual(ojo["centro"], (200.0, 250.0))
            self.assertIs(ojo["dudoso"], False)
            self.assertIsNone(ojo["usable"])

    def test_3_dos_centros_iguales_solo_con_centro_cada_campo(self):
        ojos = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.0)])["ojos"]
        for ojo in ojos:
            self.assertEqual(ojo, {"contorno": None, "recuadro": None, "centro": (200.0, 250.0), "ancho": 0,
                                   "aproximado": False, "valido": False, "usable": None, "motivo": None,
                                   "detalle": None, "dudoso": False, "nombre": None})

    def test_3_dos_contornos_con_el_mismo_centro_solo_pierden_el_valido(self):
        ojos = cara_con_ojos([ojo_crudo(200, 250, 60, 20), ojo_crudo(200, 250, 60, 20)])["ojos"]
        for ojo in ojos:
            self.assertFalse(ojo["valido"])
            self.assertFalse(ojo["aproximado"])
            self.assertIsNotNone(ojo["contorno"])
            self.assertIsNotNone(ojo["recuadro"])
            self.assertEqual(ojo["ancho"], 60)

    def test_3_a_menos_de_001_pero_no_iguales_se_aproxima_y_queda_invalido(self):
        ojos = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.005)])["ojos"]
        for ojo in ojos:
            self.assertFalse(ojo["valido"])
            self.assertTrue(ojo["aproximado"])
            self.assertIsNotNone(ojo["recuadro"])

    def test_C11_a_exactamente_001_px_ya_son_validos(self):
        ojos = cara_con_ojos([ojo_solo_centro(0.0, 250.0), ojo_solo_centro(0.01, 250.0)], recuadro=(-100, 100, 400, 480))["ojos"]
        self.assertTrue(ojos[0]["valido"] and ojos[1]["valido"])

    def test_C11_a_001_o_mas_siguen_siendo_validos(self):
        ojos = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.02)])["ojos"]
        self.assertTrue(ojos[0]["valido"] and ojos[1]["valido"])

    def test_conserva_el_orden_de_los_ojos_y_no_toca_la_cara(self):
        cara = cara_cruda()
        cara["numero"] = 1
        antes = copy.deepcopy(cara)
        ojos = nucleo.preparar_ojos(cara)
        self.assertEqual(cara, antes)
        self.assertLess(ojos[0]["centro"][0], ojos[1]["centro"][0])  # el orden de llegada


class E3_E6_E9_Estado_del_ojo(unittest.TestCase):
    def test_un_ojo_normal_es_usable_sin_motivo(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)]))
        for ojo in cara["ojos"]:
            self.assertIs(ojo["usable"], True)
            self.assertIsNone(ojo["motivo"])

    def test_devuelve_una_copia(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)])
        a, b = cara["ojos"]
        antes = copy.deepcopy(a)
        resultado = nucleo.estado_del_ojo(a, b, cara, ajustes())
        self.assertEqual(a, antes)
        self.assertIsNot(resultado, a)

    def test_ojo_invalido(self):
        alineado = {"contorno": [(10 + 5 * k, 50.0) for k in range(8)], "centro": None}
        cara = con_estado(cara_con_ojos([alineado, ojo_crudo(310, 250, 60)]))
        self.assertIs(cara["ojos"][0]["usable"], False)
        self.assertEqual(cara["ojos"][0]["motivo"], "contorno inválido")

    def test_E6_cara_de_9_px_de_ancho_con_ojo_minimo_12(self):
        # Los dos ojos de 9 px de ancho: los dos «demasiado pequeño»; con ojo_minimo 7, los dos usables.
        base = cara_con_ojos([ojo_crudo(190, 250, 9, 4), ojo_crudo(310, 250, 9, 4)])
        pequena = con_estado(base, ojo_minimo=12)
        for ojo in pequena["ojos"]:
            self.assertIs(ojo["usable"], False)
            self.assertEqual(ojo["motivo"], "demasiado pequeño")
            self.assertEqual(ojo["detalle"], {"ancho_px": ojo["ancho"], "minimo_px": 12.0})
        for ojo in con_estado(base, ojo_minimo=7)["ojos"]:
            self.assertIs(ojo["usable"], True)

    def test_el_ancho_igual_al_minimo_no_es_pequeno(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 12, 4), ojo_crudo(310, 250, 12, 4)]), ojo_minimo=12)
        self.assertTrue(all(o["usable"] for o in cara["ojos"]))

    def test_con_ojo_minimo_0_el_paso_de_tamano_nunca_salta(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 2, 1), ojo_crudo(310, 250, 2, 1)]), ojo_minimo=0)
        self.assertTrue(all(o["usable"] for o in cara["ojos"]))

    def test_contorno_aplastado_menos_de_la_mitad_del_otro(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 20, 6), ojo_crudo(310, 250, 50, 15)]), ojo_minimo=12)
        pequeno, grande = cara["ojos"]
        self.assertEqual(pequeno["motivo"], "contorno aplastado")
        self.assertEqual(pequeno["detalle"], {"ancho_px": pequeno["ancho"], "ancho_del_otro_px": grande["ancho"]})
        self.assertIs(grande["usable"], True)

    def test_justo_la_mitad_no_es_aplastado(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 24, 8), ojo_crudo(310, 250, 48, 16)]), ojo_minimo=12)
        self.assertEqual([o["ancho"] for o in cara["ojos"]], [24, 48])
        self.assertTrue(cara["ojos"][0]["usable"])

    def test_si_el_otro_ojo_es_invalido_no_hay_aplastado(self):
        alineado = {"contorno": [(10 + 5 * k, 50.0) for k in range(8)], "centro": None}
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 14, 5), alineado]), ojo_minimo=12)
        self.assertTrue(cara["ojos"][0]["usable"])

    def test_E9_centro_fuera_del_recuadro_de_la_cara(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 700, 60)])
        resultado = con_estado(cara)
        self.assertTrue(resultado["ojos"][0]["usable"])
        self.assertEqual(resultado["ojos"][1]["motivo"], "fuera de su cara")
        self.assertFalse(resultado["ojos"][1]["usable"])

    def test_E9_los_cuatro_bordes_de_la_cara_cuentan_como_dentro_y_un_pelo_mas_alla_no(self):
        x1, y1, x2, y2 = (100, 100, 400, 480)
        casos = [((x1, 250.0), True), ((x1 - 0.01, 250.0), False), ((x2, 250.0), True), ((x2 + 0.01, 250.0), False),
                 ((200.0, y1), True), ((200.0, y1 - 0.01), False), ((200.0, y2), True), ((200.0, y2 + 0.01), False)]
        for centro, dentro in casos:
            with self.subTest(centro=centro):
                cara = cara_con_ojos([ojo_crudo(190, 250, 40, 12), ojo_crudo(310, 250, 40, 12)], recuadro=(x1, y1, x2, y2))
                cara["ojos"][0]["centro"] = centro
                resultado = nucleo.estado_del_ojo(cara["ojos"][0], cara["ojos"][1], cara, ajustes())
                self.assertIs(resultado["usable"], dentro)

    def test_E9_el_borde_de_la_cara_cuenta_como_dentro(self):
        cara = cara_con_ojos([ojo_crudo(100, 250, 40, 12), ojo_crudo(310, 250, 40, 12)])
        centro = cara["ojos"][0]["centro"]
        cara["ojos"][0]["centro"] = (100.0, centro[1])
        self.assertTrue(nucleo.estado_del_ojo(cara["ojos"][0], cara["ojos"][1], cara, ajustes())["usable"])
        cara["ojos"][0]["centro"] = (99.9, centro[1])
        self.assertEqual(nucleo.estado_del_ojo(cara["ojos"][0], cara["ojos"][1], cara, ajustes())["motivo"], "fuera de su cara")

    def test_E3_un_ojo_de_13_px_junto_a_otro_de_31_o_mas_es_aplastado_y_con_ojo_minimo_12_no_es_pequeno(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 13, 5), ojo_crudo(310, 250, 31, 9)]), ojo_minimo=12)
        self.assertEqual(cara["ojos"][0]["motivo"], "contorno aplastado")

    def test_el_solape_y_la_duda_no_se_deciden_aqui(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 14, 5), ojo_crudo(310, 250, 16, 5)]), ojo_minimo=12)
        self.assertTrue(all(o["usable"] for o in cara["ojos"]))
        self.assertTrue(all(not o["dudoso"] for o in cara["ojos"]))


class E17_El_orden_de_los_filtros(unittest.TestCase):
    """Un ojo con las cinco condiciones a la vez; se le quita una cada vez y el motivo baja un puesto."""

    CARA = (100, 100, 400, 480)

    def _caso(self, alineado, ancho, ancho_otro, fuera, solapado):
        # El ojo de prueba va primero; el otro, a la derecha.
        cx, cy = (190, 700) if fuera else (190, 250)
        if alineado:
            crudo = {"contorno": [(cx - 4 + k, cy) for k in range(8)], "centro": None}
        else:
            crudo = ojo_crudo(cx, cy, ancho, max(1, ancho / 3))
        cara = cara_con_ojos([crudo, ojo_crudo(310, 250, ancho_otro, ancho_otro / 3)], recuadro=self.CARA, numero=2)
        # Un ojo aceptado de otra cara (de mayor puntuación) que cubre al de prueba (IoU 0,8) si `solapado`, y lejos si no.
        propio = cara["ojos"][0]["recuadro"]
        desplazamiento = 0 if solapado else 200
        ajeno = cara_con_ojos([
            {"contorno": contorno((propio[0] + propio[2]) / 2 + desplazamiento, (propio[1] + propio[3]) / 2,
                                  max(ancho, 40) * 1.12, max(ancho, 40) / 3 * 1.12), "centro": None},
            ojo_crudo(310, 250, max(ancho, 40) * 1.12)], recuadro=self.CARA, puntuacion=0.99, numero=1)
        return cara, ajeno

    def _motivo(self, **quita):
        condiciones = dict(alineado=True, ancho=8, ancho_otro=50, fuera=True, solapado=True)
        condiciones.update(quita)
        cara, ajeno = self._caso(**condiciones)
        a = ajustes(ojo_minimo=12)
        resueltas = nucleo.resolver_solapes([ajeno_con_estado(ajeno, a), cara_con_estado(cara, a)])
        propia = next(c for c in resueltas if c["numero"] == 2)
        return propia["ojos"][0]["motivo"]

    def test_con_las_cinco_condiciones_manda_contorno_invalido(self):
        self.assertEqual(self._motivo(), "contorno inválido")

    def test_quitando_una_condicion_cada_vez_el_motivo_baja_un_puesto(self):
        self.assertEqual(self._motivo(alineado=False), "demasiado pequeño")
        self.assertEqual(self._motivo(alineado=False, ancho=20), "contorno aplastado")
        self.assertEqual(self._motivo(alineado=False, ancho=40, ancho_otro=50), "fuera de su cara")
        self.assertEqual(self._motivo(alineado=False, ancho=40, ancho_otro=50, fuera=False), "solapa con el ojo de la cara 1")
        self.assertIsNone(self._motivo(alineado=False, ancho=40, ancho_otro=50, fuera=False, solapado=False))


def cara_con_estado(cara, a):
    c = copy.deepcopy(cara)
    o0, o1 = c["ojos"]
    c["ojos"] = [nucleo.estado_del_ojo(o0, o1, c, a), nucleo.estado_del_ojo(o1, o0, c, a)]
    return c


ajeno_con_estado = cara_con_estado


class E18_Perfil(unittest.TestCase):
    def test_74_px_entre_centros_en_una_cara_de_300_es_perfil_y_76_no(self):
        for distancia, nota in ((74, ["de perfil o girada"]), (76, [])):
            with self.subTest(distancia=distancia):
                cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0 + distancia, 250.0)], recuadro=(100, 100, 400, 480))
                self.assertEqual(nucleo.marcar_perfil(cara), nota)

    def test_justo_en_el_limite_no_es_perfil(self):
        cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(275.0, 250.0)], recuadro=(100, 100, 400, 480))
        self.assertEqual(nucleo.marcar_perfil(cara), [])

    def test_6_si_cualquiera_de_los_dos_ojos_es_invalido_no_se_juzga_el_perfil(self):
        for invalido in (0, 1):
            with self.subTest(invalido=invalido):
                cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(230.0, 250.0)], recuadro=(100, 100, 400, 480))
                self.assertEqual(nucleo.marcar_perfil(cara), ["de perfil o girada"])
                cara["ojos"][invalido]["valido"] = False
                self.assertEqual(nucleo.marcar_perfil(cara), [])

    def test_6_dos_ojos_invalidos_con_el_mismo_centro_no_dan_perfil(self):
        cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(200.0, 250.0)], recuadro=(100, 100, 400, 480))
        self.assertEqual(nucleo.marcar_perfil(cara), [])

    def test_la_distancia_es_la_de_los_centros_en_2d(self):
        cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(230.0, 290.0)], recuadro=(100, 100, 400, 480))  # 50
        self.assertEqual(nucleo.marcar_perfil(cara), ["de perfil o girada"])

    def test_sin_centro_en_algun_ojo_no_hay_nota_y_no_cambia_el_estado(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 20), ojo_crudo(210, 250, 20)])
        cara["ojos"][1]["centro"] = None
        self.assertEqual(nucleo.marcar_perfil(cara), [])
        antes = copy.deepcopy(cara)
        nucleo.marcar_perfil(cara)
        self.assertEqual(cara, antes)

    def test_devuelve_una_lista_nueva_cada_vez(self):
        cara = cara_con_ojos([ojo_solo_centro(200.0, 250.0), ojo_solo_centro(230.0, 250.0)])
        a, b = nucleo.marcar_perfil(cara), nucleo.marcar_perfil(cara)
        self.assertEqual(a, b)
        self.assertIsNot(a, b)


class E8_Resolver_solapes(unittest.TestCase):
    A = ajustes(ojo_minimo=12)

    def _cara(self, numero, puntuacion, cx, cy=250, ancho=60, base=0):
        cara = cara_con_ojos([ojo_crudo(cx, cy, ancho), ojo_crudo(cx + 120, cy, ancho)],
                             recuadro=(base + 100, 100, base + 500, 480), puntuacion=puntuacion, numero=numero)
        return cara_con_estado(cara, self.A)

    def test_E8_se_queda_el_ojo_de_la_cara_de_mayor_puntuacion(self):
        alta = self._cara(1, 0.95, 190)
        baja = self._cara(2, 0.80, 190 + 6)  # el mismo ojo, corrido 6 px: IoU alto
        resultado = {c["numero"]: c for c in nucleo.resolver_solapes([alta, baja])}
        self.assertTrue(resultado[1]["ojos"][0]["usable"])
        ojo = resultado[2]["ojos"][0]
        self.assertFalse(ojo["usable"])
        self.assertEqual(ojo["motivo"], "solapa con el ojo de la cara 1")
        self.assertEqual(set(ojo["detalle"]), {"iou", "cara_solapada"})
        self.assertEqual(ojo["detalle"]["cara_solapada"], 1)
        self.assertGreater(ojo["detalle"]["iou"], 0.5)
        # el otro ojo de la cara 2 está corrido los mismos 6 px respecto al otro de la cara 1: también solapa
        self.assertEqual(resultado[2]["ojos"][1]["motivo"], "solapa con el ojo de la cara 1")

    def test_manda_la_puntuacion_no_el_orden_de_entrada(self):
        alta = self._cara(1, 0.95, 190)
        baja = self._cara(2, 0.80, 196)
        for orden in ([alta, baja], [baja, alta]):
            resultado = {c["numero"]: c for c in nucleo.resolver_solapes(orden)}
            self.assertEqual(resultado[2]["ojos"][0]["motivo"], "solapa con el ojo de la cara 1")
            self.assertTrue(resultado[1]["ojos"][0]["usable"])

    def test_5_con_dos_ojos_aceptados_se_nombra_el_de_mayor_iou_aunque_llegue_despues(self):
        # La cara 1 (0,95) y la 2 (0,90) no se pisan entre sí; la 3 (0,80) se pisa con las dos, más con la 2.
        a = self._cara(1, 0.95, 190)
        b = self._cara(2, 0.90, 190 + 24)
        c = self._cara(3, 0.80, 190 + 16)
        iou_a = nucleo.iou(c["ojos"][0]["recuadro"], a["ojos"][0]["recuadro"])
        iou_b = nucleo.iou(c["ojos"][0]["recuadro"], b["ojos"][0]["recuadro"])
        self.assertGreater(iou_a, 0.5)
        self.assertGreater(iou_b, 0.5)
        self.assertLess(iou_a, iou_b)
        self.assertLessEqual(nucleo.iou(a["ojos"][0]["recuadro"], b["ojos"][0]["recuadro"]), 0.5)
        ojo = {x["numero"]: x for x in nucleo.resolver_solapes([a, b, c])}[3]["ojos"][0]
        self.assertEqual(ojo["motivo"], "solapa con el ojo de la cara 2")
        self.assertEqual(ojo["detalle"]["cara_solapada"], 2)
        self.assertEqual(ojo["detalle"]["iou"], iou_b)

    def test_5_si_empatan_se_nombra_el_primero_aceptado(self):
        a = self._cara(1, 0.95, 190)
        b = self._cara(2, 0.90, 190 + 20)      # ojo corrido +20 de a
        c = self._cara(3, 0.80, 190 + 10)      # ojo en medio: la misma IoU con los dos (simetría)
        self.assertEqual(nucleo.iou(c["ojos"][0]["recuadro"], a["ojos"][0]["recuadro"]),
                         nucleo.iou(c["ojos"][0]["recuadro"], b["ojos"][0]["recuadro"]))
        ojo = {x["numero"]: x for x in nucleo.resolver_solapes([a, b, c])}
        # b se pisa con a (IoU > 0,5) y queda fuera; c solo se compara con a
        self.assertEqual(ojo[3]["ojos"][0]["motivo"], "solapa con el ojo de la cara 1")

    def test_se_conserva_el_orden_de_las_caras_de_entrada(self):
        alta, baja = self._cara(1, 0.95, 190), self._cara(2, 0.80, 700)
        self.assertEqual([c["numero"] for c in nucleo.resolver_solapes([baja, alta])], [2, 1])

    def test_empate_de_puntuacion_gana_el_numero_menor(self):
        uno, dos = self._cara(1, 0.9, 190), self._cara(2, 0.9, 196)
        resultado = {c["numero"]: c for c in nucleo.resolver_solapes([dos, uno])}
        self.assertTrue(resultado[1]["ojos"][0]["usable"])
        self.assertFalse(resultado[2]["ojos"][0]["usable"])

    def test_iou_exactamente_0_5_no_solapa(self):
        # Dos recuadros de 10 × 10: uno de x 0 a 10, otro de x 3,333... no da 0,5 exacto; se usa 10 × 10 y 20 × 10 → 100 / 200.
        a = cara_con_ojos([_ojo_de_recuadro(0, 0, 10, 10), _ojo_de_recuadro(300, 0, 310, 10)], recuadro=(0, -50, 400, 50), puntuacion=0.9, numero=1)
        b = cara_con_ojos([_ojo_de_recuadro(0, 0, 20, 10), _ojo_de_recuadro(350, 0, 360, 10)], recuadro=(0, -50, 400, 50), puntuacion=0.8, numero=2)
        a, b = (cara_con_estado(c, ajustes(ojo_minimo=0)) for c in (a, b))
        self.assertEqual(nucleo.iou(a["ojos"][0]["recuadro"], b["ojos"][0]["recuadro"]), 0.5)
        resultado = {c["numero"]: c for c in nucleo.resolver_solapes([a, b])}
        self.assertTrue(resultado[2]["ojos"][0]["usable"])

    def test_dos_ojos_de_la_misma_cara_no_se_comparan(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(192, 250, 60)], numero=1)  # dos ojos casi iguales
        cara = cara_con_estado(cara, self.A)
        resultado = nucleo.resolver_solapes([cara])[0]
        for ojo in resultado["ojos"]:
            self.assertNotEqual(ojo["motivo"], "solapa con el ojo de la cara 1")

    def test_un_ojo_no_usable_no_tapa_a_otro(self):
        alta = self._cara(1, 0.95, 190)
        alta["ojos"][0]["usable"] = False
        alta["ojos"][0]["motivo"] = "fuera de su cara"
        baja = self._cara(2, 0.80, 196)
        resultado = {c["numero"]: c for c in nucleo.resolver_solapes([alta, baja])}
        self.assertTrue(resultado[2]["ojos"][0]["usable"])
        self.assertEqual(resultado[1]["ojos"][0]["motivo"], "fuera de su cara")  # el que ya tenía motivo se queda con él

    def test_cadena_a_tapa_b_y_b_no_tapa_c(self):
        # A y B solapan; B y C solapan; A y C no. B queda tapado y no tapa a C.
        a = self._cara(1, 0.95, 190)
        b = self._cara(2, 0.90, 190 + 15)
        c = self._cara(3, 0.80, 190 + 30)
        self.assertLessEqual(nucleo.iou(a["ojos"][0]["recuadro"], c["ojos"][0]["recuadro"]), 0.5)
        self.assertGreater(nucleo.iou(a["ojos"][0]["recuadro"], b["ojos"][0]["recuadro"]), 0.5)
        self.assertGreater(nucleo.iou(b["ojos"][0]["recuadro"], c["ojos"][0]["recuadro"]), 0.5)
        resultado = {x["numero"]: x for x in nucleo.resolver_solapes([a, b, c])}
        self.assertFalse(resultado[2]["ojos"][0]["usable"])
        self.assertTrue(resultado[3]["ojos"][0]["usable"])

    def test_no_cambia_lo_que_recibe_y_devuelve_copias(self):
        alta, baja = self._cara(1, 0.95, 190), self._cara(2, 0.80, 196)
        antes = copy.deepcopy([alta, baja])
        resultado = nucleo.resolver_solapes([alta, baja])
        self.assertEqual([alta, baja], antes)
        self.assertIsNot(resultado[0], alta)


def _ojo_de_recuadro(x1, y1, x2, y2):
    """Un ojo crudo cuyo contorno ocupa justo el recuadro dado (8 puntos del perímetro de un rectángulo)."""
    xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
    return {"contorno": [(x1, y1), (xm, y1), (x2, y1), (x2, ym), (x2, y2), (xm, y2), (x1, y2), (x1, ym)], "centro": None}


class E14_Dudosos(unittest.TestCase):
    def _cara(self, ancho_a, ancho_b, **mandos):
        cara = cara_con_ojos([ojo_crudo(190, 250, ancho_a, ancho_a / 3), ojo_crudo(310, 250, ancho_b, ancho_b / 3)])
        return con_estado(cara, **mandos)

    def test_E14_14_px_con_ojo_minimo_12_y_otro_de_16_es_dudoso(self):
        cara = self._cara(14, 16, ojo_minimo=12, ojos_dudosos=False)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        dudoso = resultado["ojos"][0]
        self.assertIs(dudoso["usable"], False)
        self.assertEqual(dudoso["motivo"], "dudoso")
        self.assertEqual(dudoso["detalle"], {"ancho_px": dudoso["ancho"], "limite_de_duda_px": 15.0,
                                             "ancho_del_otro_px": resultado["ojos"][1]["ancho"]})
        self.assertTrue(resultado["ojos"][1]["usable"])

    def test_E14_con_ojos_dudosos_en_si_sigue_usable_y_con_la_nota(self):
        cara = self._cara(14, 16, ojo_minimo=12, ojos_dudosos=True)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=True))[0]
        self.assertIs(resultado["ojos"][0]["usable"], True)
        self.assertIs(resultado["ojos"][0]["dudoso"], True)
        self.assertIs(resultado["ojos"][1]["dudoso"], False)

    def test_E14_justo_en_la_banda_de_15_px_no_es_dudoso(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190.5, 250, 15, 5), ojo_crudo(310, 250, 20, 6)]), ojo_minimo=12, ojos_dudosos=False)
        self.assertEqual([o["ancho"] for o in cara["ojos"]], [15, 20])
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertTrue(all(o["usable"] for o in resultado["ojos"]))

    def test_justo_en_065_del_otro_no_es_dudoso(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190.5, 250, 13, 4), ojo_crudo(310, 250, 20, 6)]), ojo_minimo=0, ojos_dudosos=False)
        self.assertEqual([o["ancho"] for o in cara["ojos"]], [13, 20])
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=0, ojos_dudosos=False))[0]
        self.assertTrue(all(o["usable"] for o in resultado["ojos"]))

    def test_E14_15_px_no_es_dudoso_en_ningun_caso(self):
        for dudosos in (True, False):
            with self.subTest(dudosos=dudosos):
                cara = self._cara(15, 16, ojo_minimo=12, ojos_dudosos=dudosos)
                resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=dudosos))[0]
                self.assertTrue(all(o["usable"] and not o["dudoso"] for o in resultado["ojos"]))

    def test_dudoso_por_proporcion_menos_de_065_del_otro(self):
        # 20 y 32: 20 < 0,65 × 32 = 20,8. No es aplastado (20 ≥ 16) y supera 1,25 × 12 = 15.
        cara = self._cara(20, 32, ojo_minimo=12, ojos_dudosos=False)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertEqual(resultado["ojos"][0]["motivo"], "dudoso")
        cara = self._cara(21, 32, ojo_minimo=12, ojos_dudosos=False)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertTrue(resultado["ojos"][0]["usable"])

    def test_con_ojo_minimo_0_la_banda_de_tamano_es_0(self):
        cara = self._cara(3, 3.5, ojo_minimo=0, ojos_dudosos=False)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=0, ojos_dudosos=False))[0]
        self.assertTrue(all(o["usable"] for o in resultado["ojos"]))

    def test_un_ojo_ya_no_usable_no_se_toca(self):
        cara = self._cara(14, 16, ojo_minimo=12)
        cara["ojos"][0]["usable"] = False
        cara["ojos"][0]["motivo"] = "solapa con el ojo de la cara 1"
        cara["ojos"][0]["detalle"] = {"iou": 0.7, "cara_solapada": 1}
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertEqual(resultado["ojos"][0]["motivo"], "solapa con el ojo de la cara 1")
        self.assertIs(resultado["ojos"][0]["dudoso"], False)

    def test_si_el_otro_ojo_es_invalido_solo_cuenta_el_tamano(self):
        alineado = {"contorno": [(10 + 5 * k, 50.0) for k in range(8)], "centro": None}
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 16, 5), alineado]), ojo_minimo=12)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertTrue(resultado["ojos"][0]["usable"])  # 16 no es menos de 15; la proporción no cuenta sin otro ojo válido
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 14, 5), alineado]), ojo_minimo=12)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))[0]
        self.assertEqual(resultado["ojos"][0]["motivo"], "dudoso")

    def test_no_cambia_lo_que_recibe(self):
        cara = self._cara(14, 16, ojo_minimo=12)
        antes = copy.deepcopy(cara)
        resultado = nucleo.marcar_dudosos([cara], ajustes(ojo_minimo=12, ojos_dudosos=False))
        self.assertEqual(cara, antes)
        self.assertIsNot(resultado[0], cara)


class C8_a_C13_Nombrar_ojos(unittest.TestCase):
    def _nombres(self, c0, c1):
        cara = cara_con_ojos([ojo_solo_centro(*c0), ojo_solo_centro(*c1)], recuadro=(0, 0, 1000, 1000))
        return [o["nombre"] for o in nucleo.nombrar_ojos(cara)["ojos"]]

    def test_C8_izquierda_es_el_de_menor_x_sin_importar_el_orden(self):
        # Los ojos salen ordenados: izquierda primero, llegaran como llegaran.
        self.assertEqual(self._nombres((120.0, 100.0), (80.0, 100.0)), ["izquierda de la imagen", "derecha de la imagen"])
        self.assertEqual(self._nombres((80.0, 100.0), (120.0, 100.0)), ["izquierda de la imagen", "derecha de la imagen"])

    def test_C9_con_el_orden_intercambiado_los_mismos_nombres(self):
        a = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)])
        b = copy.deepcopy(a)
        b["ojos"].reverse()
        na = {o["centro"]: o["nombre"] for o in nucleo.nombrar_ojos(a)["ojos"]}
        nb = {o["centro"]: o["nombre"] for o in nucleo.nombrar_ojos(b)["ojos"]}
        self.assertEqual(na, nb)

    def test_C10_dx_3_y_dy_60_arriba_y_abajo(self):
        self.assertEqual(self._nombres((100.0, 100.0), (103.0, 160.0)), ["arriba de la imagen", "abajo de la imagen"])
        self.assertEqual(self._nombres((103.0, 160.0), (100.0, 100.0)), ["arriba de la imagen", "abajo de la imagen"])

    def test_C11_dos_ojos_con_el_mismo_centro_sin_nombre(self):
        self.assertEqual(self._nombres((100.0, 100.0), (100.0, 100.0)), [None, None])

    def test_C11_un_ojo_sin_centro_sin_nombres(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)])
        cara["ojos"][1]["centro"] = None
        self.assertEqual([o["nombre"] for o in nucleo.nombrar_ojos(cara)["ojos"]], [None, None])

    def test_C13_a_45_grados_exactos_izquierda_y_derecha(self):
        self.assertEqual(self._nombres((100.0, 100.0), (140.0, 140.0)), ["izquierda de la imagen", "derecha de la imagen"])
        self.assertEqual(self._nombres((100.0, 100.0), (140.0, 141.0)), ["arriba de la imagen", "abajo de la imagen"])

    def test_C13_dx_0_y_dy_60_arriba_el_de_menor_y(self):
        self.assertEqual(self._nombres((100.0, 160.0), (100.0, 100.0)), ["arriba de la imagen", "abajo de la imagen"])

    def test_un_ojo_no_usable_tambien_recibe_nombre(self):
        cara = con_estado(cara_con_ojos([ojo_crudo(190, 250, 20, 6), ojo_crudo(310, 250, 50, 16)]), ojo_minimo=12)
        self.assertFalse(cara["ojos"][0]["usable"])
        self.assertEqual([o["nombre"] for o in nucleo.nombrar_ojos(cara)["ojos"]], ["izquierda de la imagen", "derecha de la imagen"])

    def test_7_un_ojo_invalido_recibe_nombre_y_el_otro_tambien(self):
        for invalido in (0, 1):
            with self.subTest(invalido=invalido):
                cara = cara_con_ojos([ojo_solo_centro(80.0, 100.0), ojo_solo_centro(120.0, 100.0)])
                cara["ojos"][invalido]["valido"] = False
                self.assertEqual([o["nombre"] for o in nucleo.nombrar_ojos(cara)["ojos"]], ["izquierda de la imagen", "derecha de la imagen"])

    def test_7_si_los_dos_son_invalidos_no_se_nombra_ninguno_aunque_tengan_centro(self):
        cara = cara_con_ojos([ojo_solo_centro(80.0, 100.0), ojo_solo_centro(120.0, 100.0)])
        for ojo in cara["ojos"]:
            ojo["valido"] = False
        self.assertEqual([o["nombre"] for o in nucleo.nombrar_ojos(cara)["ojos"]], [None, None])

    def test_sobre_una_copia(self):
        cara = cara_con_ojos([ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)])
        antes = copy.deepcopy(cara)
        resultado = nucleo.nombrar_ojos(cara)
        self.assertEqual(cara, antes)
        self.assertIsNot(resultado, cara)


class H1_El_centro_del_detector_manda(unittest.TestCase):
    """Con contorno y centro, manda el centro del detector; el contorno solo da el recuadro."""

    def test_un_ojo_con_contorno_y_centro_conserva_el_centro_dado(self):
        crudo = ojo_crudo(190, 250, 60)
        crudo["centro"] = (200.5, 251.0)
        ojo = cara_con_ojos([crudo, ojo_crudo(310, 250, 60)])["ojos"][0]
        self.assertEqual(ojo["centro"], (200.5, 251.0))
        self.assertEqual(ojo["recuadro"], nucleo.caja_de_puntos(ojo["contorno"]))  # el contorno sigue dando el recuadro
        self.assertFalse(ojo["aproximado"])

    def test_la_distancia_entre_ojos_usa_el_centro_dado(self):
        # El ojo derecho, solo con centro, se aproxima con la distancia entre centros: si manda el centro dado (300),
        # el óvalo mide lo de 100 px; si mandara el del contorno (190), mediría lo de 120 px.
        a = ojo_crudo(190, 250, 60)
        a["centro"] = (200.0, 250.0)
        ojos = cara_con_ojos([a, {"contorno": None, "centro": (300.0, 250.0)}])["ojos"]
        self.assertEqual(ojos[1]["contorno"], nucleo.ojo_aproximado((300.0, 250.0), 100.0))

    def test_sin_centro_dado_el_centro_es_el_del_recuadro(self):
        ojo = cara_con_ojos([ojo_crudo(190.3, 250.3, 60, 20), ojo_crudo(310, 250, 60, 20)])["ojos"][0]
        self.assertEqual(ojo["centro"], nucleo.centro_del_recuadro(ojo["recuadro"]))

    def test_el_nombre_sale_del_centro_dado(self):
        # Contornos a la derecha y a la izquierda, pero centros dados al revés: el nombre sigue a los centros.
        a, b = ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)
        a["centro"], b["centro"] = (330.0, 250.0), (170.0, 250.0)
        cara = cara_con_ojos([a, b])
        nombrada = nucleo.nombrar_ojos(cara)
        por_nombre = {o["nombre"]: o["centro"] for o in nombrada["ojos"]}
        self.assertEqual(por_nombre["izquierda de la imagen"], (170.0, 250.0))


def en_lote(imagenes, detector, entorno=None, ajustes_=None, **cambios):
    a = ajustes_ if ajustes_ is not None else mandos(**cambios)
    return nucleo.procesar_lote(imagenes, detector, a, entorno if entorno is not None else [])


class H7_Los_ojos_salen_ordenados(unittest.TestCase):
    def _nombres(self, cara_cruda_):
        r = en_lote([imagen()], detector_falso([cara_cruda_]))
        return [o["nombre"] for o in json.loads(r["datos"])["imagenes"][0]["caras"][0]["ojos"]]

    def test_izquierda_antes_que_derecha_aunque_el_detector_los_de_al_reves(self):
        base = cara_sencilla()
        al_reves = copy.deepcopy(base)
        al_reves["ojos"].reverse()
        self.assertEqual(self._nombres(base), ["izquierda de la imagen", "derecha de la imagen"])
        self.assertEqual(self._nombres(al_reves), ["izquierda de la imagen", "derecha de la imagen"])

    def test_cara_tumbada_arriba_antes_que_abajo(self):
        # Ojos casi en vertical: el de abajo llega primero.
        tumbada = cara_del_ejemplo((100, 100, 300, 400), 0.9, (180, 300, 210, 315), (185, 200, 215, 215))
        self.assertEqual(self._nombres(tumbada), ["arriba de la imagen", "abajo de la imagen"])
        arriba_primero = copy.deepcopy(tumbada)
        arriba_primero["ojos"].reverse()
        self.assertEqual(self._nombres(arriba_primero), ["arriba de la imagen", "abajo de la imagen"])

    def test_cara_tumbada_informe_y_datos_con_el_mismo_orden(self):
        tumbada = cara_del_ejemplo((100, 100, 300, 400), 0.9, (180, 300, 210, 315), (185, 200, 215, 215))
        r = en_lote([imagen()], detector_falso([tumbada]))
        lineas = [l for l in r["informe"].split("\n") if l.startswith("  Ojo")]
        self.assertTrue(lineas[0].startswith("  Ojo arriba de la imagen"), lineas)
        self.assertTrue(lineas[1].startswith("  Ojo abajo de la imagen"), lineas)
        ojos = json.loads(r["datos"])["imagenes"][0]["caras"][0]["ojos"]
        self.assertLess(ojos[0]["recuadro"][1], ojos[1]["recuadro"][1])

    def test_sin_nombres_por_la_x_del_centro_y_si_empatan_por_la_y(self):
        cara = cara_con_ojos([ojo_crudo(300, 100, 60), ojo_crudo(100, 300, 60)])
        for ojo in cara["ojos"]:
            ojo["valido"] = False                      # los dos inválidos: no se nombra ninguno
        n = nucleo.nombrar_ojos(cara)
        self.assertEqual([o["nombre"] for o in n["ojos"]], [None, None])
        self.assertEqual([o["centro"][0] for o in n["ojos"]], sorted(o["centro"][0] for o in n["ojos"]))
        empate = cara_con_ojos([ojo_crudo(100, 300, 60), ojo_crudo(100, 200, 60)])
        for ojo in empate["ojos"]:
            ojo["valido"] = False
        n = nucleo.nombrar_ojos(empate)
        self.assertEqual([o["centro"][1] for o in n["ojos"]], [200.0, 300.0])

    def test_un_ojo_sin_centro_va_el_ultimo(self):
        cara = cara_con_ojos([ojo_crudo(300, 100, 60), ojo_crudo(100, 300, 60)])
        cara["ojos"][0]["centro"] = None                      # el primero, sin centro: sin nombres, y al final
        n = nucleo.nombrar_ojos(cara)
        self.assertEqual([o["nombre"] for o in n["ojos"]], [None, None])
        self.assertIsNotNone(n["ojos"][0]["centro"])
        self.assertIsNone(n["ojos"][1]["centro"])

    def test_nombrar_ojos_sigue_sin_tocar_la_cara_recibida(self):
        cara = cara_con_ojos([ojo_crudo(310, 250, 60), ojo_crudo(190, 250, 60)])
        antes = copy.deepcopy(cara)
        nucleo.nombrar_ojos(cara)
        self.assertEqual(cara, antes)


if __name__ == "__main__":
    unittest.main()
