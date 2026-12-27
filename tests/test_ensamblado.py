# SPDX-License-Identifier: GPL-3.0-or-later
"""B10, E1 a E5, E7, E10 a E13, E15, F1, F4 y H2 a H6: el ensamblado del núcleo."""
import copy
import json
import unittest

import _ruta  # noqa: F401
from _fabrica import (
    ENTORNO_DEL_EJEMPLO,
    ajustes,
    cara_con_ojos,
    cara_cruda,
    cara_del_ejemplo,
    cara_sencilla,
    caras_del_ejemplo,
    con_estado,
    detector_falso,
    imagen,
    mandos,
    ojo_de_caja,
)
from pupila import nucleo


class E15_E7_Unir_pasadas(unittest.TestCase):
    def _c(self, recuadro, puntuacion):
        return cara_cruda(recuadro=recuadro, puntuacion=puntuacion)

    def test_E7_una_cara_solo_en_la_segunda_pasada_aparece_y_cuenta_como_extra(self):
        a = self._c((100, 100, 300, 400), 0.9)
        b = self._c((600, 100, 800, 400), 0.8)
        unidas, extras = nucleo.unir_pasadas([a], [b])
        self.assertEqual([c["recuadro"] for c in unidas], [a["recuadro"], b["recuadro"]])
        self.assertEqual(extras, 1)

    def test_E7_E15_la_misma_cara_con_iou_091_es_una_y_se_queda_la_de_mayor_puntuacion(self):
        a = self._c((100, 100, 300, 400), 0.90)
        b = self._c((108, 96, 306, 396), 0.95)
        self.assertAlmostEqual(nucleo.iou(a["recuadro"], b["recuadro"]), 0.91, delta=0.005)
        unidas, extras = nucleo.unir_pasadas([a], [b])
        self.assertEqual(len(unidas), 1)
        self.assertEqual(unidas[0]["puntuacion"], 0.95)
        self.assertEqual(unidas[0]["recuadro"], b["recuadro"])
        self.assertEqual(extras, 0)
        unidas, _ = nucleo.unir_pasadas([self._c((100, 100, 300, 400), 0.95)], [self._c((108, 96, 306, 396), 0.90)])
        self.assertEqual(unidas[0]["puntuacion"], 0.95)

    def test_en_un_empate_de_puntuacion_se_queda_la_que_ya_estaba(self):
        a = self._c((100, 100, 300, 400), 0.9)
        b = self._c((108, 96, 306, 396), 0.9)
        unidas, _ = nucleo.unir_pasadas([a], [b])
        self.assertEqual(unidas[0]["recuadro"], a["recuadro"])

    def test_la_que_gana_ocupa_el_sitio_de_la_anterior(self):
        a1, a2, a3 = self._c((0, 0, 100, 100), 0.9), self._c((200, 0, 300, 100), 0.8), self._c((400, 0, 500, 100), 0.7)
        b = self._c((204, 0, 304, 100), 0.99)
        unidas, extras = nucleo.unir_pasadas([a1, a2, a3], [b])
        self.assertEqual([c["puntuacion"] for c in unidas], [0.9, 0.99, 0.7])
        self.assertEqual(extras, 0)

    def test_E15_ejemplo_2_una_pequena_dentro_de_una_grande_son_dos_caras(self):
        grande = self._c((100, 100, 500, 600), 0.9)
        chica = self._c((200, 200, 300, 300), 0.8)
        self.assertAlmostEqual(nucleo.iou(grande["recuadro"], chica["recuadro"]), 0.05, delta=1e-9)
        unidas, extras = nucleo.unir_pasadas([grande], [chica])
        self.assertEqual(len(unidas), 2)
        self.assertEqual(extras, 1)

    def test_iou_exactamente_0_5_son_dos_caras(self):
        a, b = self._c((0, 0, 10, 10), 0.9), self._c((0, 0, 20, 10), 0.8)
        self.assertEqual(nucleo.iou(a["recuadro"], b["recuadro"]), 0.5)
        unidas, extras = nucleo.unir_pasadas([a], [b])
        self.assertEqual((len(unidas), extras), (2, 1))

    def test_E15_dos_caras_de_la_segunda_pasada_que_se_solapan_entre_si_se_conservan_las_dos(self):
        b1 = self._c((100, 100, 300, 400), 0.9)
        b2 = self._c((108, 96, 306, 396), 0.95)
        unidas, extras = nucleo.unir_pasadas([], [b1, b2])
        self.assertEqual(len(unidas), 2)
        self.assertEqual(extras, 2)

    def test_una_cara_de_la_segunda_que_solapa_con_dos_de_la_primera_se_une_solo_con_la_de_mayor_iou(self):
        a1, a2 = self._c((0, 0, 100, 100), 0.9), self._c((60, 0, 160, 100), 0.8)
        b = self._c((50, 0, 150, 100), 0.99)  # IoU con a1 = 50/150 → 0,33 ... con a2 = 90/110 → 0,82
        self.assertGreater(nucleo.iou(b["recuadro"], a2["recuadro"]), nucleo.iou(b["recuadro"], a1["recuadro"]))
        unidas, _ = nucleo.unir_pasadas([a1, a2], [b])
        self.assertEqual([c["puntuacion"] for c in unidas], [0.9, 0.99])

    def test_una_lista_vacia_devuelve_la_otra(self):
        a = self._c((100, 100, 300, 400), 0.9)
        self.assertEqual(nucleo.unir_pasadas([a], []), ([a], 0))
        self.assertEqual(nucleo.unir_pasadas([], []), ([], 0))

    def test_conserva_el_orden_de_la_primera_y_anade_extras_al_final_en_su_orden(self):
        a1, a2 = self._c((0, 0, 100, 100), 0.9), self._c((200, 0, 300, 100), 0.8)
        b1, b2 = self._c((700, 0, 800, 100), 0.5), self._c((500, 0, 600, 100), 0.6)
        unidas, extras = nucleo.unir_pasadas([a1, a2], [b1, b2])
        self.assertEqual([c["puntuacion"] for c in unidas], [0.9, 0.8, 0.5, 0.6])
        self.assertEqual(extras, 2)

    def test_no_cambia_lo_que_recibe_y_devuelve_copias(self):
        a, b = self._c((100, 100, 300, 400), 0.9), self._c((600, 100, 800, 400), 0.8)
        antes = copy.deepcopy(([a], [b]))
        unidas, _ = nucleo.unir_pasadas([a], [b])
        self.assertEqual(([a], [b]), antes)
        unidas[0]["puntuacion"] = 0
        self.assertEqual(a["puntuacion"], 0.9)


class B10_Ventana_de_la_cara(unittest.TestCase):
    A = ajustes(margen=0.2, suavizado=0.2)

    def _cara(self, ojos_usables):
        cara = con_estado(cara_con_ojos([ojo_de_caja(150, 250, 190, 265), ojo_de_caja(290, 250, 330, 265)]))
        for ojo, usable in zip(cara["ojos"], ojos_usables):
            ojo["usable"] = usable
        return cara

    def _una(self, cara, k):
        return nucleo.dibujar_ventana(cara["ojos"][k]["contorno"], 1536, 1024, self.A["margen"], self.A["suavizado"])

    def test_con_dos_ojos_usables_es_la_union_de_sus_dos_ventanas(self):
        cara = self._cara([True, True])
        esperado = nucleo.unir_ventanas([self._una(cara, 0), self._una(cara, 1)])
        self.assertEqual(nucleo.ventana_de_la_cara(cara, self.A, 1536, 1024), esperado)

    def test_con_un_solo_ojo_usable_es_solo_esa(self):
        for k in (0, 1):
            with self.subTest(k=k):
                cara = self._cara([k == 0, k == 1])
                self.assertEqual(nucleo.ventana_de_la_cara(cara, self.A, 1536, 1024), self._una(cara, k))

    def test_con_ninguno_es_none(self):
        self.assertIsNone(nucleo.ventana_de_la_cara(self._cara([False, False]), self.A, 1536, 1024))

    def test_un_ojo_usable_que_cae_fuera_de_la_imagen_da_none(self):
        cara = self._cara([True, False])
        self.assertIsNone(nucleo.ventana_de_la_cara(cara, self.A, 100, 100))

    def test_no_cambia_la_cara(self):
        cara = self._cara([True, True])
        antes = copy.deepcopy(cara)
        nucleo.ventana_de_la_cara(cara, self.A, 1536, 1024)
        self.assertEqual(cara, antes)


class Procesar_imagen(unittest.TestCase):
    def _procesar(self, caras, detector=None, numero=1, img=None, **cambios):
        detector = detector or detector_falso(caras)
        a = nucleo.validar_ajustes(mandos(**cambios))
        return nucleo.procesar_imagen(img or imagen(), numero, detector, a), detector

    def test_el_resultado_trae_las_ocho_claves(self):
        r, _ = self._procesar([cara_sencilla()])
        self.assertEqual(list(r), ["numero", "ancho", "alto", "caras", "descartadas", "ve_candidatas", "extras", "ventana"])
        self.assertEqual((r["numero"], r["ancho"], r["alto"], r["extras"]), (1, 1536, 1024, 0))

    def test_E1_sin_caras_listas_vacias_y_ventana_none_sin_excepcion(self):
        r, _ = self._procesar([])
        self.assertEqual((r["caras"], r["descartadas"], r["ventana"]), ([], [], None))

    def test_el_detector_se_llama_con_el_suelo_030_o_el_umbral_si_es_menor(self):
        _, d = self._procesar([], umbral=0.5)
        self.assertEqual(d.llamadas, [("normal", 0.3)])
        _, d = self._procesar([], umbral=0.2)
        self.assertEqual(d.llamadas, [("normal", 0.2)])

    def test_con_busqueda_hay_una_segunda_llamada_ampliada(self):
        _, d = self._procesar([], busqueda=True)
        self.assertEqual([m for m, _ in d.llamadas], ["normal", "ampliada"])
        _, d = self._procesar([], busqueda=False)
        self.assertEqual([m for m, _ in d.llamadas], ["normal"])

    def test_E2_candidata_de_032_sin_caras_sale_descartada(self):
        r, _ = self._procesar([cara_cruda(recuadro=(10, 10, 60, 70), puntuacion=0.32)])
        self.assertEqual(r["caras"], [])
        self.assertEqual(r["descartadas"], [{"recuadro": (10, 10, 60, 70), "puntuacion": 0.32}])
        self.assertTrue(r["ve_candidatas"])

    def test_un_detector_que_no_ve_candidatas_deja_descartadas_vacia_y_ve_candidatas_falso(self):
        d = detector_falso([cara_cruda(recuadro=(10, 10, 60, 70), puntuacion=0.32)], ve_candidatas=False)
        r, _ = self._procesar(None, detector=d)
        self.assertEqual(r["descartadas"], [])
        self.assertIs(r["ve_candidatas"], False)

    def test_las_caras_vienen_numeradas_y_completas(self):
        r, _ = self._procesar([cara_sencilla(x=600, ancho=120, alto=150), cara_sencilla(x=100)])
        self.assertEqual([c["numero"] for c in r["caras"]], [1, 2])
        self.assertEqual(r["caras"][0]["recuadro"], (100, 100, 250, 280))
        for cara in r["caras"]:
            self.assertEqual(set(cara), {"numero", "recuadro", "puntuacion", "ojos", "notas", "ventana"})
            for ojo in cara["ojos"]:
                self.assertIsNotNone(ojo["usable"])
                self.assertIsNotNone(ojo["nombre"])

    def test_E3_cara_de_perfil_ojo_lejano_aplastado_numerada_y_con_ventana_solo_del_otro(self):
        perfil = cara_del_ejemplo((100, 100, 250, 290), 0.7, (160, 164, 173, 177), (180, 162, 211, 177))
        r, _ = self._procesar([perfil])
        cara = r["caras"][0]
        self.assertEqual(cara["numero"], 1)
        self.assertEqual(cara["notas"], ["de perfil o girada"])
        self.assertEqual(cara["ojos"][0]["motivo"], "contorno aplastado")
        self.assertTrue(cara["ojos"][1]["usable"])
        solo = nucleo.dibujar_ventana(cara["ojos"][1]["contorno"], 1536, 1024, 0.0, 0.0)
        self.assertEqual(cara["ventana"], solo)

    def test_E4_contorno_degenerado_no_usable(self):
        for contorno in ([(10.0, 20.0 + 3 * k) for k in range(8)], [(10.0, 20.0)] * 10):
            with self.subTest(contorno=contorno[:2]):
                cara = cara_sencilla()
                cara["ojos"][0] = {"contorno": contorno, "centro": None}
                r, _ = self._procesar([cara])
                ojo = [o for o in r["caras"][0]["ojos"] if not o["usable"]]
                self.assertEqual(len(ojo), 1)
                self.assertEqual(ojo[0]["motivo"], "contorno inválido")

    def test_E5_una_cara_sin_ojos_usables_se_numera_pero_no_tiene_ventana(self):
        grande, media, chica = cara_sencilla(x=100, ancho=300, alto=380, ancho_ojo=60), cara_sencilla(x=600, ancho=210, alto=265, ancho_ojo=8), cara_sencilla(x=1000, ancho=150, alto=190, ancho_ojo=30)
        r, _ = self._procesar([chica, media, grande])
        self.assertEqual([c["numero"] for c in r["caras"]], [1, 2, 3])
        self.assertIsNotNone(r["caras"][0]["ventana"])
        self.assertIsNone(r["caras"][1]["ventana"])
        self.assertEqual([o["motivo"] for o in r["caras"][1]["ojos"]], ["demasiado pequeño"] * 2)
        self.assertIsNotNone(r["caras"][2]["ventana"])

    def test_la_ventana_de_la_imagen_es_la_union_de_las_de_sus_caras(self):
        r, _ = self._procesar([cara_sencilla(x=100), cara_sencilla(x=600, ancho=120, alto=150)])
        self.assertEqual(r["ventana"], nucleo.unir_ventanas([c["ventana"] for c in r["caras"]]))

    def test_las_cinco_condiciones_se_aplican_en_su_orden_con_el_solape_entre_caras(self):
        a = cara_sencilla(x=100, puntuacion=0.95)
        b = cara_sencilla(x=100, y=104, puntuacion=0.80, ancho=148)  # casi la misma cara: sus ojos solapan con los de la otra
        r, _ = self._procesar([a, b])
        motivos = [o["motivo"] for c in r["caras"] for o in c["ojos"]]
        self.assertEqual(sum(1 for m in motivos if m and m.startswith("solapa con el ojo de la cara")), 2)

    def test_marca_dudosos_con_ojos_dudosos_si(self):
        cara = cara_sencilla(ancho_ojo=14)
        cara["ojos"][1] = ojo_de_caja(190, 160, 206, 175)
        r, _ = self._procesar([cara], ojos_dudosos=True)
        self.assertTrue(any(o["dudoso"] and o["usable"] for o in r["caras"][0]["ojos"]))
        r, _ = self._procesar([cara], ojos_dudosos=False)
        self.assertTrue(any(o["motivo"] == "dudoso" for o in r["caras"][0]["ojos"]))

    def test_E7_con_busqueda_la_cara_que_solo_ve_la_segunda_pasada_aparece(self):
        d = detector_falso([cara_sencilla(x=100)], ampliada=[cara_sencilla(x=100), cara_sencilla(x=700, ancho=100, alto=130)])
        r, _ = self._procesar(None, detector=d, busqueda=True)
        self.assertEqual(len(r["caras"]), 2)
        self.assertEqual(r["extras"], 1)

    def test_E7_la_misma_cara_en_las_dos_pasadas_es_una(self):
        a = cara_sencilla(x=100, puntuacion=0.90)
        b = cara_sencilla(x=104, puntuacion=0.95)
        d = detector_falso([a], ampliada=[b])
        r, _ = self._procesar(None, detector=d, busqueda=True)
        self.assertEqual(len(r["caras"]), 1)
        self.assertEqual(r["caras"][0]["puntuacion"], 0.95)
        self.assertEqual(r["extras"], 0)

    def test_una_cara_mala_en_la_segunda_pasada_tambien_se_valida(self):
        d = detector_falso([cara_sencilla()], ampliada=[cara_cruda(puntuacion=7)])
        with self.assertRaises(nucleo.ErrorDelDetector):
            self._procesar(None, detector=d, busqueda=True)

    def test_un_dato_malo_del_detector_es_error_del_detector_con_cara_y_pasada(self):
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            self._procesar([cara_sencilla(), cara_cruda(puntuacion=1.7)], numero=4)
        self.assertIn("cara 2 de la búsqueda normal", str(e.exception))
        self.assertNotIn("imagen", str(e.exception))  # el número de imagen lo antepone el lote, no esta función

    def test_E10_no_toca_la_imagen_y_se_la_da_al_detector_tal_cual(self):
        img = imagen(pixeles=[[1, 2, 3], [4, 5, 6]])
        antes = copy.deepcopy(img)
        vistas = []

        def detector(imagen_, modo, suelo):
            vistas.append(imagen_)
            return {"caras": [cara_sencilla()], "ve_candidatas": True}

        self._procesar(None, detector=detector, img=img)
        self.assertEqual(img, antes)
        self.assertIs(vistas[0], img)

    def test_no_cambia_lo_que_devuelve_el_detector_ni_los_ajustes(self):
        a = nucleo.validar_ajustes(mandos())
        antes = copy.deepcopy(a)
        nucleo.procesar_imagen(imagen(), 1, detector_falso([cara_sencilla()]), a)
        self.assertEqual(a, antes)


def lote(imagenes, detector, entorno=None, **cambios):
    return nucleo.procesar_lote(imagenes, detector, mandos(**cambios), entorno if entorno is not None else [])


class Procesar_lote(unittest.TestCase):
    def test_devuelve_las_seis_claves(self):
        r = lote([imagen()], detector_falso([cara_sencilla()]))
        self.assertEqual(list(r), ["mascaras_por_cara", "mascara_por_imagen", "informe", "datos", "n_caras", "n_ojos"])
        self.assertIsInstance(r["informe"], str)
        self.assertIsInstance(r["datos"], str)

    def test_E1_sin_caras_una_mascara_de_relleno_n_caras_0_y_0_caras_en_el_informe(self):
        r = lote([imagen()], detector_falso([]))
        self.assertEqual(r["mascaras_por_cara"], [{"imagen": 1, "cara": 0, "ventana": None}])
        self.assertEqual(r["mascara_por_imagen"], [{"imagen": 1, "ventana": None}])
        self.assertEqual((r["n_caras"], r["n_ojos"]), (0, 0))
        self.assertIn("0 caras", r["informe"])

    def test_E1_una_imagen_de_ancho_0_es_error_de_entrada_antes_de_procesar_ninguna(self):
        d = detector_falso([cara_sencilla()])
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            lote([imagen(ancho=0)], d)
        self.assertEqual(str(e.exception), "imagen 1: sin tamaño")
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            lote([imagen(), imagen(alto=0)], d)
        self.assertEqual(str(e.exception), "imagen 2: sin tamaño")
        self.assertEqual(d.llamadas, [])

    def test_el_tamano_tiene_que_ser_entero_de_1_o_mas(self):
        for ancho in (-5, 0, 1.5, True, "10", None):
            with self.subTest(ancho=ancho), self.assertRaises(nucleo.ErrorDeEntrada):
                lote([imagen(ancho=ancho)], detector_falso([]))

    def test_una_imagen_de_1_por_1_vale(self):
        r = lote([imagen(ancho=1, alto=1)], detector_falso([]))
        self.assertEqual(r["n_caras"], 0)

    def test_los_ajustes_malos_son_error_de_entrada_antes_que_el_tamano(self):
        with self.assertRaises(nucleo.ErrorDeEntrada) as e:
            nucleo.procesar_lote([imagen(ancho=0)], detector_falso([]), ajustes(margen=3), [])
        self.assertIn("margen", str(e.exception))

    def test_E1_un_error_cualquiera_del_detector_sube_tal_cual_sin_imagen_n(self):
        class Raro(Exception):
            pass

        def detector(imagen_, modo, suelo):
            raise Raro("mensaje original")

        with self.assertRaises(Raro) as e:
            lote([imagen()], detector)
        self.assertEqual(str(e.exception), "mensaje original")

    def test_un_error_del_detector_lleva_imagen_n_delante(self):
        def detector(imagen_, modo, suelo):
            raise nucleo.ErrorDelDetector("el detector devolvió datos inválidos: 68 puntos")

        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            lote([imagen(), imagen()], detector)
        self.assertEqual(str(e.exception), "imagen 1: el detector devolvió datos inválidos: 68 puntos")

    def test_el_error_de_una_cara_mala_lleva_el_numero_de_la_imagen_donde_falla(self):
        d = detector_falso({"a": [cara_sencilla()], "b": [cara_cruda(puntuacion=9)]})
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            lote([imagen(pixeles="a"), imagen(pixeles="b")], d)
        self.assertTrue(str(e.exception).startswith("imagen 2: el detector devolvió datos inválidos"))

    def test_E11_lote_de_tres_con_2_0_y_1_caras(self):
        d = detector_falso({"a": [cara_sencilla(x=100), cara_sencilla(x=600, ancho=120, alto=150)], "b": [], "c": [cara_sencilla(x=300)]})
        r = lote([imagen(pixeles="a"), imagen(pixeles="b"), imagen(pixeles="c")], d)
        self.assertEqual([(m["imagen"], m["cara"]) for m in r["mascaras_por_cara"]], [(1, 1), (1, 2), (3, 1)])
        self.assertTrue(all(m["ventana"] is not None for m in r["mascaras_por_cara"]))
        self.assertEqual([m["imagen"] for m in r["mascara_por_imagen"]], [1, 2, 3])
        self.assertIsNone(r["mascara_por_imagen"][1]["ventana"])
        self.assertIsNotNone(r["mascara_por_imagen"][0]["ventana"])
        self.assertEqual(r["n_caras"], 3)
        self.assertEqual(r["n_ojos"], 6)
        lineas = r["informe"].split("\n")
        self.assertEqual(next(l for l in lineas if l.startswith("Imagen ")).split(":")[0], "Imagen 1 (1536 × 1024)")
        self.assertEqual(sum(1 for l in lineas if l.startswith("Imagen ")), 3)
        self.assertIn("Imagen 2: 0 caras.", r["informe"])

    def test_E11_la_correspondencia_en_datos_coincide_con_las_mascaras(self):
        import json
        d = detector_falso({"a": [cara_sencilla(x=100), cara_sencilla(x=600, ancho=120, alto=150)], "b": [], "c": [cara_sencilla(x=300)]})
        r = lote([imagen(pixeles="a"), imagen(pixeles="b"), imagen(pixeles="c")], d)
        datos = json.loads(r["datos"])
        self.assertEqual([(m["imagen"], m["cara"]) for m in datos["mascaras"]], [(1, 1), (1, 2), (3, 1)])
        for k, m in enumerate(datos["mascaras"]):
            self.assertEqual(m["indice"], k)
        indices = [c["mascara"] for i in datos["imagenes"] for c in i["caras"]]
        self.assertEqual(indices, [0, 1, 2])

    def test_E12_una_imagen_con_seis_caras_da_seis_mascaras(self):
        caras = [cara_sencilla(x=20 + 220 * k, ancho=150 + k, alto=180) for k in range(6)]
        r = lote([imagen(ancho=1500, alto=400)], detector_falso(caras))
        self.assertEqual(r["n_caras"], 6)
        self.assertEqual([m["cara"] for m in r["mascaras_por_cara"]], [1, 2, 3, 4, 5, 6])

    def test_E5_la_cara_sin_ojos_usables_no_tiene_mascara_y_las_otras_conservan_numero(self):
        grande, media, chica = cara_sencilla(x=100, ancho=300, alto=380, ancho_ojo=60), cara_sencilla(x=600, ancho=210, alto=265, ancho_ojo=8), cara_sencilla(x=1000, ancho=150, alto=190, ancho_ojo=30)
        r = lote([imagen()], detector_falso([chica, media, grande]))
        self.assertEqual([m["cara"] for m in r["mascaras_por_cara"]], [1, 3])
        self.assertIn("Cara 2: ningún ojo usable", r["informe"])
        self.assertEqual((r["n_caras"], r["n_ojos"]), (3, 4))

    def test_E13_la_misma_entrada_dos_veces_da_salidas_identicas(self):
        caras = [cara_sencilla(x=100), cara_sencilla(x=600, ancho=120, alto=150)]
        a = lote([imagen()], detector_falso(caras), entorno=list(ENTORNO_DEL_EJEMPLO))
        b = lote([imagen()], detector_falso(caras), entorno=list(ENTORNO_DEL_EJEMPLO))
        self.assertEqual(a, b)

    def test_E10_el_lote_no_modifica_las_imagenes_ni_los_ajustes_ni_el_entorno(self):
        imgs = [imagen(pixeles=[[1, 2], [3, 4]])]
        a = mandos()
        entorno = list(ENTORNO_DEL_EJEMPLO)
        antes = copy.deepcopy((imgs, a, entorno))
        nucleo.procesar_lote(imgs, detector_falso([cara_sencilla()]), a, entorno)
        self.assertEqual((imgs, a, entorno), antes)

    def test_lista_de_imagenes_vacia_es_relleno_sin_error(self):
        r = lote([], detector_falso([]))
        self.assertEqual(r["mascaras_por_cara"], [{"imagen": 1, "cara": 0, "ventana": None}])
        self.assertEqual(r["mascara_por_imagen"], [])
        self.assertEqual((r["n_caras"], r["n_ojos"]), (0, 0))
        self.assertTrue(r["informe"].endswith("Sin imágenes."))

    def test_el_entorno_se_copia_al_principio_del_informe_sin_interpretar(self):
        r = lote([imagen()], detector_falso([]), entorno=list(ENTORNO_DEL_EJEMPLO))
        self.assertEqual(r["informe"].split("\n")[:4], ENTORNO_DEL_EJEMPLO)

    def test_F1_cero_una_y_muchas_caras(self):
        for n in (0, 1, 2, 7):
            with self.subTest(n=n):
                caras = [cara_sencilla(x=20 + 200 * k, ancho=150 + k) for k in range(n)]
                r = lote([imagen(ancho=1600, alto=400)], detector_falso(caras))
                self.assertEqual(r["n_caras"], n)
                self.assertEqual(r["n_ojos"], 2 * n)
                self.assertEqual(len(r["mascaras_por_cara"]), max(1, n))

    def test_F4_dos_detectores_con_distinto_orden_de_puntos_dan_las_mismas_salidas(self):
        base = [cara_sencilla(x=100, ancho=300, alto=380, ancho_ojo=60), cara_sencilla(x=600, ancho=210, alto=265, ancho_ojo=40)]
        raro = copy.deepcopy(base)
        raro.reverse()
        for cara in raro:
            for ojo in cara["ojos"]:
                ojo["contorno"] = ojo["contorno"][3:] + ojo["contorno"][:3]
                ojo["contorno"].reverse()
        a = lote([imagen()], detector_falso(base), entorno=list(ENTORNO_DEL_EJEMPLO))
        b = lote([imagen()], detector_falso(raro), entorno=list(ENTORNO_DEL_EJEMPLO))
        self.assertEqual(a["datos"], b["datos"])
        self.assertEqual(a["informe"], b["informe"])
        self.assertEqual(a["mascaras_por_cara"], b["mascaras_por_cara"])
        self.assertEqual(a["mascara_por_imagen"], b["mascara_por_imagen"])

    def test_F4_los_nombres_no_dependen_del_orden_en_que_el_detector_da_los_dos_ojos(self):
        base = cara_sencilla(x=100)
        al_reves = copy.deepcopy(base)
        al_reves["ojos"].reverse()
        a = json.loads(lote([imagen()], detector_falso([base]))["datos"])["imagenes"][0]["caras"][0]["ojos"]
        b = json.loads(lote([imagen()], detector_falso([al_reves]))["datos"])["imagenes"][0]["caras"][0]["ojos"]
        self.assertEqual({o["nombre"]: o["recuadro"] for o in a}, {o["nombre"]: o["recuadro"] for o in b})

    def test_el_ejemplo_cuenta_5_ojos_usables_de_6(self):
        r = lote([imagen()], detector_falso(caras_del_ejemplo()), entorno=list(ENTORNO_DEL_EJEMPLO))
        self.assertEqual((r["n_caras"], r["n_ojos"]), (3, 5))


def en_lote(imagenes, detector, entorno=None, ajustes_=None, **cambios):
    a = ajustes_ if ajustes_ is not None else mandos(**cambios)
    return nucleo.procesar_lote(imagenes, detector, a, entorno if entorno is not None else [])


class H2_El_numero_de_imagen_lo_pone_solo_el_lote(unittest.TestCase):
    def test_validar_cara_cruda_ya_no_escribe_imagen(self):
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nucleo.validar_cara_cruda(cara_cruda(puntuacion=9), 3)
        self.assertNotIn("imagen", str(e.exception))
        self.assertIn("cara 3", str(e.exception))

    def test_el_lote_la_antepone_una_sola_vez(self):
        d = detector_falso({"a": [cara_sencilla()], "b": [cara_cruda(puntuacion=9)]})
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            en_lote([imagen(pixeles="a"), imagen(pixeles="b")], d)
        texto = str(e.exception)
        self.assertTrue(texto.startswith("imagen 2: el detector devolvió datos inválidos: cara 1 de la búsqueda normal"), texto)
        self.assertEqual(texto.count("imagen"), 1)

    def test_procesar_imagen_suelto_no_lleva_numero_de_imagen(self):
        d = detector_falso([cara_cruda(puntuacion=9)])
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nucleo.procesar_imagen(imagen(), 4, d, nucleo.validar_ajustes(ajustes()))
        self.assertNotIn("imagen", str(e.exception))


def detector_de_dos_pasadas(normal, ampliada):
    """Un detector que da un resultado entero distinto en cada modo (para probar la validación del resultado)."""
    def detector(imagen_, modo, suelo):
        return copy.deepcopy(normal if modo == "normal" else ampliada)
    return detector


class H3_El_resultado_del_detector_se_valida_entero(unittest.TestCase):
    def _falla(self, resultado, *trozos):
        d = detector_de_dos_pasadas(resultado, resultado)
        try:
            en_lote([imagen()], d)
        except nucleo.ErrorDelDetector as e:
            for trozo in trozos:
                self.assertIn(trozo, str(e))
            self.assertIn("el detector devolvió datos inválidos", str(e))
        else:
            self.fail("tenía que fallar")

    def test_falta_caras(self):
        self._falla({"ve_candidatas": True}, "falta `caras`")

    def test_falta_ve_candidatas(self):
        self._falla({"caras": []}, "falta `ve_candidatas`")

    def test_el_resultado_no_es_un_diccionario(self):
        for malo in (None, [], "caras", 3):
            with self.subTest(malo=malo):
                self._falla(malo, "no es un diccionario")

    def test_caras_no_es_una_lista(self):
        for malo in (None, "dos", {"a": 1}, 3):
            with self.subTest(malo=malo):
                self._falla({"caras": malo, "ve_candidatas": True}, "`caras` no es una lista")

    def test_ve_candidatas_no_es_un_bool(self):
        for malo in (None, 1, 0, "si"):
            with self.subTest(malo=malo):
                self._falla({"caras": [], "ve_candidatas": malo}, "`ve_candidatas` no es sí o no")

    def test_nunca_es_un_error_de_python(self):
        for malo in (None, [], {}, {"caras": 5}, {"caras": [], "ve_candidatas": 7}, {"ve_candidatas": True}):
            with self.subTest(malo=malo), self.assertRaises(nucleo.ErrorDelDetector):
                en_lote([imagen()], detector_de_dos_pasadas(malo, malo))

    def test_en_la_segunda_pasada_tambien_y_dice_cual(self):
        bueno = {"caras": [], "ve_candidatas": True}
        d = detector_de_dos_pasadas(bueno, {"ve_candidatas": True})
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            en_lote([imagen()], d, ajustes_=mandos(busqueda=True))
        self.assertIn("búsqueda ampliada", str(e.exception))
        self.assertIn("falta `caras`", str(e.exception))

    def test_sin_busqueda_la_segunda_no_se_pide_ni_se_valida(self):
        bueno = {"caras": [], "ve_candidatas": True}
        d = detector_de_dos_pasadas(bueno, {"roto": 1})
        en_lote([imagen()], d)  # no lanza


class H4_Ve_candidatas_con_dos_pasadas(unittest.TestCase):
    def _ve(self, normal, ampliada):
        d = detector_de_dos_pasadas({"caras": [], "ve_candidatas": normal}, {"caras": [], "ve_candidatas": ampliada})
        r = nucleo.procesar_imagen(imagen(), 1, d, nucleo.validar_ajustes(mandos(busqueda=True)))
        return r["ve_candidatas"]

    def test_vale_si_solo_si_lo_dicen_las_dos(self):
        self.assertIs(self._ve(True, True), True)
        self.assertIs(self._ve(True, False), False)
        self.assertIs(self._ve(False, True), False)
        self.assertIs(self._ve(False, False), False)

    def test_sin_busqueda_solo_cuenta_la_primera(self):
        d = detector_de_dos_pasadas({"caras": [], "ve_candidatas": True}, {"caras": [], "ve_candidatas": False})
        self.assertIs(nucleo.procesar_imagen(imagen(), 1, d, nucleo.validar_ajustes(mandos()))["ve_candidatas"], True)

    def test_si_la_segunda_no_las_ve_no_hay_descartadas_aunque_la_primera_si(self):
        cand = cara_cruda(recuadro=(40, 700, 74, 740), puntuacion=0.38)
        d = detector_de_dos_pasadas({"caras": [cand], "ve_candidatas": True}, {"caras": [cand], "ve_candidatas": False})
        r = nucleo.procesar_imagen(imagen(), 1, d, nucleo.validar_ajustes(mandos(busqueda=True)))
        self.assertEqual(r["descartadas"], [])
        self.assertIs(r["ve_candidatas"], False)


class H5_El_mensaje_dice_en_que_pasada_esta_la_cara(unittest.TestCase):
    def test_cara_2_de_la_busqueda_ampliada(self):
        normal = {"caras": [cara_sencilla()], "ve_candidatas": True}
        ampliada = {"caras": [cara_sencilla(x=600), cara_cruda(puntuacion=9)], "ve_candidatas": True}
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            en_lote([imagen()], detector_de_dos_pasadas(normal, ampliada), ajustes_=mandos(busqueda=True))
        self.assertIn("cara 2 de la búsqueda ampliada", str(e.exception))
        self.assertTrue(str(e.exception).startswith("imagen 1: "))

    def test_la_primera_pasada_dice_normal(self):
        normal = {"caras": [cara_cruda(puntuacion=9)], "ve_candidatas": True}
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            en_lote([imagen()], detector_de_dos_pasadas(normal, normal), ajustes_=mandos(busqueda=True))
        self.assertIn("cara 1 de la búsqueda normal", str(e.exception))

    def test_validar_cara_cruda_recibe_la_pasada(self):
        with self.assertRaises(nucleo.ErrorDelDetector) as e:
            nucleo.validar_cara_cruda(cara_cruda(puntuacion=9), 2, "ampliada")
        self.assertIn("cara 2 de la búsqueda ampliada", str(e.exception))


class H6_Unir_pasadas_contra_la_primera_tal_como_llego(unittest.TestCase):
    def _c(self, recuadro, puntuacion):
        return cara_cruda(recuadro=recuadro, puntuacion=puntuacion)

    def test_una_de_la_primera_contra_dos_de_la_segunda(self):
        primera = self._c((0, 0, 100, 100), 0.50)
        b1 = self._c((30, 0, 130, 100), 0.90)    # IoU con la primera: 0,538; gana el sitio
        b2 = self._c((-30, 0, 70, 100), 0.95)    # IoU con la primera: 0,538; con b1 solo 0,25
        self.assertGreater(nucleo.iou(primera["recuadro"], b1["recuadro"]), 0.5)
        self.assertGreater(nucleo.iou(primera["recuadro"], b2["recuadro"]), 0.5)
        self.assertLess(nucleo.iou(b1["recuadro"], b2["recuadro"]), 0.5)
        unidas, extras = nucleo.unir_pasadas([primera], [b1, b2])
        # b2 se compara con la primera tal como llegó, no con b1: es la misma cara, no una extra.
        self.assertEqual(len(unidas), 1)
        self.assertEqual(extras, 0)
        self.assertEqual(unidas[0]["puntuacion"], 0.95)
        self.assertEqual(unidas[0]["recuadro"], b2["recuadro"])

    def test_la_puntuacion_se_compara_con_la_que_ocupa_el_sitio_en_ese_momento(self):
        primera = self._c((0, 0, 100, 100), 0.50)
        b1 = self._c((30, 0, 130, 100), 0.90)
        b2 = self._c((-30, 0, 70, 100), 0.80)    # menos que b1, que ya ocupa el sitio: no lo cambia
        unidas, extras = nucleo.unir_pasadas([primera], [b1, b2])
        self.assertEqual((len(unidas), extras, unidas[0]["puntuacion"]), (1, 0, 0.90))


if __name__ == "__main__":
    unittest.main()
