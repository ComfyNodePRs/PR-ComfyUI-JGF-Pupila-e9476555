# SPDX-License-Identifier: GPL-3.0-or-later
"""D1 a D5, E2 y E4 en los datos, y H8 a H12: construir los datos, redactarlos, formatearlos y serializarlos."""
import copy
import json
import unittest

import _ruta  # noqa: F401
from _fabrica import (
    ENTORNO_DEL_EJEMPLO,
    INFORME_DEL_EJEMPLO,
    ajustes,
    cara_cruda,
    cara_del_ejemplo,
    cara_sencilla,
    caras_del_ejemplo,
    detector_falso,
    imagen,
    mandos,
    ojo_crudo,
    ojo_de_caja,
)
from pupila import nucleo


def lote_de_ejemplo(**cambios):
    """El lote de una imagen del ejemplo, procesado de verdad; con margen 0 para que los recuadros sean los del texto."""
    a = ajustes(**dict(dict(margen=0.0, suavizado=0.0), **cambios))
    return nucleo.procesar_lote([imagen()], detector_falso(caras_del_ejemplo()), a, list(ENTORNO_DEL_EJEMPLO))


def es_json_puro(valor):
    if valor is None or isinstance(valor, (bool, int, float, str)):
        return True
    if isinstance(valor, list):
        return all(es_json_puro(v) for v in valor)
    if isinstance(valor, dict):
        return all(isinstance(k, str) and es_json_puro(v) for k, v in valor.items())
    return False  # tuplas, conjuntos, objetos


class D4_Formato_decimal(unittest.TestCase):
    def test_097_con_coma(self):
        self.assertEqual(nucleo.formato_decimal(0.97, 2), "0,97")

    def test_ceros_a_la_derecha_y_sin_decimales(self):
        self.assertEqual(nucleo.formato_decimal(1.0, 2), "1,00")
        self.assertEqual(nucleo.formato_decimal(0.5, 2), "0,50")
        self.assertEqual(nucleo.formato_decimal(7.0, 0), "7")
        self.assertNotIn(",", nucleo.formato_decimal(7.4, 0))
        self.assertEqual(nucleo.formato_decimal(5, 2), "5,00")

    def test_la_mitad_va_hacia_arriba_como_en_todo_el_nucleo(self):
        self.assertEqual(nucleo.formato_decimal(0.125, 2), "0,13")
        self.assertEqual(nucleo.formato_decimal(0.5, 0), "1")
        self.assertEqual(nucleo.formato_decimal(2.5, 0), "3")
        self.assertEqual(nucleo.formato_decimal(0.285, 2), "0,29")
        self.assertEqual(nucleo.formato_decimal(0.974, 2), "0,97")
        self.assertEqual(nucleo.formato_decimal(0.975, 2), "0,98")

    def test_sin_separador_de_miles(self):
        self.assertEqual(nucleo.formato_decimal(1234567.891, 2), "1234567,89")

    def test_negativos_y_el_cero_negativo(self):
        self.assertEqual(nucleo.formato_decimal(-1.5, 1), "-1,5")
        self.assertEqual(nucleo.formato_decimal(-0.001, 2), "0,00")

    def test_no_finitos_y_bool_son_value_error(self):
        for malo in (float("nan"), float("inf"), True, "0,5", None):
            with self.subTest(malo=malo), self.assertRaises(ValueError):
                nucleo.formato_decimal(malo, 2)

    def test_los_decimales_tienen_que_ser_un_entero_de_0_o_mas(self):
        for malo in (-1, 1.5, True, None):
            with self.subTest(malo=malo), self.assertRaises(ValueError):
                nucleo.formato_decimal(0.5, malo)


class D3_Plural(unittest.TestCase):
    def test_singular_plural_y_cero(self):
        self.assertEqual(nucleo.plural(1, "cara", "caras"), "1 cara")
        self.assertEqual(nucleo.plural(2, "cara", "caras"), "2 caras")
        self.assertEqual(nucleo.plural(0, "cara", "caras"), "0 caras")
        self.assertEqual(nucleo.plural(11, "ojo usable", "ojos usables"), "11 ojos usables")

    def test_un_ojo_usable_de_2(self):
        self.assertEqual(nucleo.plural(1, "ojo usable", "ojos usables") + " de 2", "1 ojo usable de 2")

    def test_lo_que_no_es_un_entero_es_value_error(self):
        for malo in (1.0, "1", None, True):
            with self.subTest(malo=malo), self.assertRaises(ValueError):
                nucleo.plural(malo, "cara", "caras")


class D5_Serializar(unittest.TestCase):
    def test_json_con_tildes_sangria_de_2_y_sin_reordenar(self):
        texto = nucleo.serializar_datos({"z": 1, "á": ["ñ", None], "a": {"b": True}})
        self.assertEqual(texto, '{\n  "z": 1,\n  "á": [\n    "ñ",\n    null\n  ],\n  "a": {\n    "b": true\n  }\n}')

    def test_leido_y_escrito_de_nuevo_es_el_mismo_texto(self):
        texto = nucleo.serializar_datos({"x": [1, 2.5, "é"], "y": {"b": 1, "a": 2}})
        self.assertEqual(nucleo.serializar_datos(json.loads(texto)), texto)

    def test_lo_que_json_no_admite_falla(self):
        for malo in ({"a": {1, 2}}, {"a": float("nan")}, {"a": object()}):
            with self.subTest(malo=malo), self.assertRaises((TypeError, ValueError)):
                nucleo.serializar_datos(malo)


class Construir_datos(unittest.TestCase):
    def setUp(self):
        self.r = lote_de_ejemplo()
        self.datos = json.loads(self.r["datos"])

    def test_las_claves_de_primer_nivel_en_su_orden(self):
        self.assertEqual(list(self.datos), ["version", "ajustes", "entorno", "imagenes", "mascaras", "n_caras", "n_ojos"])
        self.assertEqual(self.datos["version"], 1)
        self.assertEqual(self.datos["entorno"], ENTORNO_DEL_EJEMPLO)
        self.assertEqual((self.datos["n_caras"], self.datos["n_ojos"]), (3, 5))

    def test_los_seis_mandos(self):
        self.assertEqual(list(self.datos["ajustes"]), ["margen", "suavizado", "umbral", "ojo_minimo", "ojos_dudosos", "busqueda"])
        self.assertEqual(self.datos["ajustes"]["umbral"], 0.5)

    def test_la_imagen_trae_sus_claves_en_orden(self):
        imagen_ = self.datos["imagenes"][0]
        self.assertEqual(list(imagen_), ["numero", "ancho", "alto", "ve_candidatas", "extras", "descartadas", "caras"])
        self.assertEqual((imagen_["numero"], imagen_["ancho"], imagen_["alto"]), (1, 1536, 1024))
        self.assertEqual(imagen_["descartadas"], [{"recuadro": [40, 700, 74, 740], "puntuacion": 0.38}])

    def test_la_cara_y_el_ojo_traen_sus_claves_en_orden(self):
        cara = self.datos["imagenes"][0]["caras"][2]
        self.assertEqual(list(cara), ["numero", "recuadro", "puntuacion", "notas", "mascara", "ojos"])
        self.assertEqual(cara["notas"], ["de perfil o girada"])
        self.assertEqual(cara["mascara"], 2)
        self.assertEqual(list(cara["ojos"][0]), ["nombre", "usable", "motivo", "detalle", "aproximado", "dudoso", "recuadro"])

    def test_D5_el_ojo_aplastado_lleva_su_detalle_y_el_valido_su_recuadro(self):
        ojos = self.datos["imagenes"][0]["caras"][2]["ojos"]
        self.assertEqual(ojos[0]["motivo"], "contorno aplastado")
        self.assertEqual(ojos[0]["detalle"], {"ancho_px": 13, "ancho_del_otro_px": 31})
        self.assertEqual(ojos[1]["recuadro"], [1262, 462, 1293, 477])

    def test_D5_todo_son_tipos_de_json_y_los_recuadros_listas_de_enteros(self):
        resultados = [nucleo.procesar_imagen(imagen(), 1, detector_falso(caras_del_ejemplo()), nucleo.validar_ajustes(ajustes(margen=0.0, suavizado=0.0)))]
        datos = nucleo.construir_datos(resultados, nucleo.validar_ajustes(ajustes(margen=0.0, suavizado=0.0)), list(ENTORNO_DEL_EJEMPLO),
                                       [{"imagen": 1, "cara": k, "ventana": None} for k in (1, 2, 3)])
        self.assertTrue(es_json_puro(datos))
        for cara in datos["imagenes"][0]["caras"]:
            self.assertIsInstance(cara["recuadro"], list)
            self.assertTrue(all(type(v) is int for v in cara["recuadro"]))
            for ojo in cara["ojos"]:
                self.assertTrue(ojo["recuadro"] is None or (isinstance(ojo["recuadro"], list) and all(type(v) is int for v in ojo["recuadro"])))

    def test_D5_E4_un_ojo_invalido_sale_usable_falso_con_recuadro_null(self):
        cara = cara_del_ejemplo((100, 100, 300, 400), 0.9, (140, 160, 180, 175), (220, 160, 260, 175))
        cara["ojos"][0] = {"contorno": [(10.0, 20.0 + 3 * k) for k in range(8)], "centro": None}  # puntos alineados en x = 10
        r = nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.2, suavizado=0.0), [])
        ojo = json.loads(r["datos"])["imagenes"][0]["caras"][0]["ojos"][0]
        self.assertIs(ojo["usable"], False)
        self.assertEqual(ojo["motivo"], "contorno inválido")
        self.assertIsNone(ojo["recuadro"])
        self.assertIn('"recuadro": null', r["datos"])
        self.assertEqual(nucleo.serializar_datos(json.loads(r["datos"])), r["datos"])

    def test_el_recuadro_del_ojo_no_lleva_margen(self):
        cara = cara_del_ejemplo((100, 100, 300, 400), 0.9, (140, 160, 180, 175), (220, 160, 260, 175))
        sin = json.loads(nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.0, suavizado=0.0), [])["datos"])
        con = json.loads(nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.25, suavizado=0.0), [])["datos"])
        a = sin["imagenes"][0]["caras"][0]["ojos"][0]["recuadro"]
        b = con["imagenes"][0]["caras"][0]["ojos"][0]["recuadro"]
        self.assertEqual(a, [140, 160, 180, 175])
        self.assertEqual(b, [140, 160, 180, 175])  # el del detector; el margen solo agranda la ventana

    def test_la_cara_sin_mascara_lleva_none_y_los_indices_cuentan_solo_las_que_tienen(self):
        mala = cara_del_ejemplo((600, 100, 810, 365), 0.8, (640, 160, 648, 168), (700, 160, 708, 168))  # ojos de 8 px
        buena = cara_del_ejemplo((100, 100, 400, 480), 0.9, (140, 160, 200, 175), (260, 160, 320, 175))
        r = nucleo.procesar_lote([imagen()], detector_falso([buena, mala]), ajustes(margen=0.0, suavizado=0.0), [])
        caras = json.loads(r["datos"])["imagenes"][0]["caras"]
        self.assertEqual([c["mascara"] for c in caras], [0, None])

    def test_sin_caras_el_relleno_va_en_mascaras_con_cara_0(self):
        r = nucleo.procesar_lote([imagen()], detector_falso([]), ajustes(), [])
        datos = json.loads(r["datos"])
        self.assertEqual(datos["mascaras"], [{"indice": 0, "imagen": 1, "cara": 0}])
        self.assertEqual(datos["imagenes"][0]["caras"], [])

    def test_no_cambia_lo_que_recibe(self):
        a = nucleo.validar_ajustes(ajustes())
        resultados = [nucleo.procesar_imagen(imagen(), 1, detector_falso(caras_del_ejemplo()), a)]
        mascaras = [{"imagen": 1, "cara": 1, "ventana": None}]
        antes = copy.deepcopy((resultados, a, mascaras))
        nucleo.construir_datos(resultados, a, [], mascaras)
        self.assertEqual((resultados, a, mascaras), antes)


class D1_D2_Informe(unittest.TestCase):
    def test_D1_los_datos_del_ejemplo_dan_su_texto_linea_a_linea(self):
        r = lote_de_ejemplo()
        obtenidas = r["informe"].split("\n")
        self.assertEqual(len(obtenidas), len(INFORME_DEL_EJEMPLO))
        for k, (obtenida, esperada) in enumerate(zip(obtenidas, INFORME_DEL_EJEMPLO), start=1):
            self.assertEqual(obtenida, esperada, f"línea {k}")

    def test_D1_el_informe_sale_igual_de_los_datos_leidos_de_nuevo(self):
        r = lote_de_ejemplo()
        self.assertEqual(nucleo.redactar_informe(json.loads(r["datos"])), r["informe"])

    def _datos(self):
        return json.loads(lote_de_ejemplo()["datos"])

    def _diferencias(self, a, b):
        return [(x, y) for x, y in zip(a.split("\n"), b.split("\n")) if x != y]

    def test_D2_cambiar_un_estado_en_datos_cambia_solo_su_linea(self):
        datos = self._datos()
        antes = nucleo.redactar_informe(datos)
        ojo = datos["imagenes"][0]["caras"][0]["ojos"][1]
        ojo.update(usable=False, motivo="fuera de su cara", detalle=None)
        dif = [nueva for _, nueva in self._diferencias(antes, nucleo.redactar_informe(datos))]
        self.assertEqual(dif, [
            "Imagen 1 (1536 × 1024): 3 caras · 4 ojos usables de 6 · 1 candidata descartada.",
            "  Ojo derecha de la imagen: NO usable · fuera de su cara",
            ("Máscaras: 3 (una por cara). La de la cara 1 solo lleva su ojo izquierda de la imagen. "
             "La de la cara 3 solo lleva su ojo derecha de la imagen.")])

    def test_D2_cambiar_la_puntuacion_el_nombre_y_el_recuadro(self):
        datos = self._datos()
        cara = datos["imagenes"][0]["caras"][1]
        cara["puntuacion"] = 0.5
        cara["ojos"][0]["nombre"] = "arriba de la imagen"
        cara["ojos"][1]["recuadro"] = [1, 2, 4, 8]
        texto = nucleo.redactar_informe(datos)
        self.assertIn("Cara 2 · recuadro x=130 y=210 ancho=210 alto=265 · puntuación 0,50", texto)
        self.assertIn("  Ojo arriba de la imagen: usable · recuadro x=170 y=285 ancho=43 alto=19", texto)
        self.assertIn("  Ojo derecha de la imagen: usable · recuadro x=1 y=2 ancho=3 alto=6", texto)

    def test_D2_el_texto_solo_dice_lo_que_esta_en_los_datos(self):
        datos = self._datos()
        for imagen_ in datos["imagenes"]:
            imagen_["caras"] = []
            imagen_["descartadas"] = []
        datos["entorno"] = []
        self.assertEqual(nucleo.redactar_informe(datos), "Imagen 1: 0 caras. Ninguna candidata sobre 0,50.")

    def test_D3_singular_y_plural_en_el_encabezado(self):
        datos = self._datos()
        imagen_ = datos["imagenes"][0]
        imagen_["caras"] = imagen_["caras"][:1]
        imagen_["caras"][0]["ojos"][1].update(usable=False, motivo="fuera de su cara", detalle=None)
        texto = nucleo.redactar_informe(datos)
        self.assertIn("Imagen 1 (1536 × 1024): 1 cara · 1 ojo usable de 2 · 1 candidata descartada.", texto)

    def test_D3_dos_candidatas_en_plural(self):
        datos = self._datos()
        datos["imagenes"][0]["descartadas"].append({"recuadro": [1, 2, 11, 22], "puntuacion": 0.31})
        self.assertIn("· 2 candidatas descartadas.", nucleo.redactar_informe(datos))

    def test_D4_la_puntuacion_con_coma(self):
        self.assertIn("puntuación 0,97", lote_de_ejemplo()["informe"])

    def test_E2_sin_caras_y_una_candidata_de_032_el_informe_la_nombra(self):
        r = nucleo.procesar_lote([imagen()], detector_falso([cara_cruda(recuadro=(10, 20, 60, 90), puntuacion=0.32)]), ajustes(), [])
        lineas = r["informe"].split("\n")
        self.assertEqual(lineas[0], "Imagen 1: 0 caras. Ninguna candidata sobre 0,50.")
        self.assertEqual(lineas[1], "Descartada: recuadro x=10 y=20 ancho=50 alto=70 · puntuación 0,32 (mínimo 0,50)")

    def test_el_minimo_de_la_candidata_es_el_umbral_con_2_decimales(self):
        r = nucleo.procesar_lote([imagen()], detector_falso([cara_cruda(recuadro=(10, 20, 60, 90), puntuacion=0.32)]), ajustes(umbral=0.4), [])
        self.assertIn("(mínimo 0,40)", r["informe"])

    def test_sin_caras_ni_candidatas(self):
        r = nucleo.procesar_lote([imagen(ancho=800, alto=600)], detector_falso([]), ajustes(), [])
        self.assertEqual(r["informe"], "Imagen 1: 0 caras. Ninguna candidata sobre 0,50.")

    def test_un_detector_que_no_ve_candidatas_dice_no_disponible(self):
        d = detector_falso(caras_del_ejemplo(), ve_candidatas=False)
        r = nucleo.procesar_lote([imagen()], d, ajustes(margen=0.0, suavizado=0.0), list(ENTORNO_DEL_EJEMPLO))
        self.assertIn("5 ojos usables de 6 · candidatas descartadas: no disponible.", r["informe"])
        self.assertNotIn("Descartada:", r["informe"])

    def test_sin_imagenes(self):
        datos = json.loads(nucleo.procesar_lote([], detector_falso([]), ajustes(), [])["datos"])
        self.assertEqual(nucleo.redactar_informe(datos), "Sin imágenes.")
        datos["entorno"] = ["Entorno: x"]
        self.assertEqual(nucleo.redactar_informe(datos), "Entorno: x\nSin imágenes.")

    def test_ningun_ojo_usable_lo_dice_con_los_motivos(self):
        cara = cara_del_ejemplo((100, 100, 310, 365), 0.8, (140, 160, 148, 168), (200, 160, 208, 168))
        r = nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.0, suavizado=0.0), [])
        self.assertIn("  Ojo izquierda de la imagen: NO usable · demasiado pequeño (8 px, mínimo 12)", r["informe"])
        self.assertIn("  Cara 1: ningún ojo usable", r["informe"])
        self.assertIn("Máscaras: 0.", r["informe"])

    def test_ojo_aproximado_y_dudoso_se_dicen(self):
        cara = cara_cruda(recuadro=(100, 100, 400, 480), puntuacion=0.9,
                          ojos=[{"contorno": None, "centro": (190.0, 250.0)}, ojo_de_caja(300, 245, 340, 258)])
        r = nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.0, suavizado=0.0), [])
        self.assertIn("usable · aproximado · recuadro", r["informe"])
        cara = cara_del_ejemplo((100, 100, 400, 480), 0.9, (190, 250, 212, 260), (300, 245, 340, 258))
        r = nucleo.procesar_lote([imagen()], detector_falso([cara]), ajustes(margen=0.0, suavizado=0.0, ojos_dudosos=True), [])
        self.assertIn("usable · dudoso · recuadro", r["informe"])

    def test_ojo_no_usable_por_solape_y_por_duda_con_sus_cifras(self):
        a = cara_del_ejemplo((100, 100, 400, 480), 0.95, (140, 160, 200, 175), (260, 160, 320, 175))
        b = cara_del_ejemplo((104, 104, 404, 484), 0.80, (144, 164, 204, 179), (264, 164, 324, 179))
        r = nucleo.procesar_lote([imagen()], detector_falso([a, b]), ajustes(margen=0.0, suavizado=0.0), [])
        self.assertRegex(r["informe"], r"NO usable · solapa con el ojo de la cara 1 \(IoU 0,\d\d\)")
        c = cara_del_ejemplo((100, 100, 400, 480), 0.9, (190, 250, 212, 260), (300, 245, 340, 258))
        r = nucleo.procesar_lote([imagen()], detector_falso([c]), ajustes(margen=0.0, suavizado=0.0, ojos_dudosos=False), [])
        self.assertIn("NO usable · dudoso (22 px, límite de duda 15 px, otro ojo 40 px)", r["informe"])


def en_lote(imagenes, detector, entorno=None, ajustes_=None, **cambios):
    a = ajustes_ if ajustes_ is not None else mandos(**cambios)
    return nucleo.procesar_lote(imagenes, detector, a, entorno if entorno is not None else [])


class H8_El_indice_de_mascaras_empieza_en_0(unittest.TestCase):
    def test_es_la_posicion_en_el_lote_de_salida(self):
        d = detector_falso({"a": [cara_sencilla(x=100), cara_sencilla(x=500)], "b": [cara_sencilla(x=100)]})
        r = en_lote([imagen(pixeles="a"), imagen(pixeles="b")], d)
        datos = json.loads(r["datos"])
        self.assertEqual([m["indice"] for m in datos["mascaras"]], [0, 1, 2])
        self.assertEqual([list(m) for m in datos["mascaras"]], [["indice", "imagen", "cara"]] * 3)
        for k, m in enumerate(r["mascaras_por_cara"]):
            self.assertEqual((datos["mascaras"][k]["imagen"], datos["mascaras"][k]["cara"]), (m["imagen"], m["cara"]))
        indices = [c["mascara"] for i in datos["imagenes"] for c in i["caras"]]
        self.assertEqual(indices, [0, 1, 2])


class H9_Una_linea_en_blanco_entre_imagenes(unittest.TestCase):
    def test_entre_imagen_e_imagen_una_linea_en_blanco_y_ninguna_al_final(self):
        d = detector_falso({"a": [cara_sencilla()], "b": [], "c": [cara_sencilla()]})
        informe = en_lote([imagen(pixeles="a"), imagen(pixeles="b"), imagen(pixeles="c")], d, entorno=["Entorno: x"])["informe"]
        bloques = informe.split("\n\n")
        self.assertEqual(len(bloques), 3, informe)
        self.assertTrue(bloques[0].startswith("Entorno: x\nImagen 1 ("))
        self.assertTrue(bloques[1].startswith("Imagen 2: 0 caras."))
        self.assertTrue(bloques[2].startswith("Imagen 3 ("))
        self.assertFalse(informe.endswith("\n"))
        self.assertNotIn("\n\n\n", informe)

    def test_una_sola_imagen_no_lleva_linea_en_blanco(self):
        informe = en_lote([imagen()], detector_falso([cara_sencilla()]), entorno=["Entorno: x"])["informe"]
        self.assertNotIn("\n\n", informe)

    def test_sin_imagenes_sigue_igual(self):
        self.assertEqual(en_lote([], detector_falso([]), entorno=["Entorno: x"])["informe"], "Entorno: x\nSin imágenes.")


class H10_Informe_y_datos_dan_el_recuadro_del_detector_sin_margen(unittest.TestCase):
    def test_con_margen_el_recuadro_del_ojo_es_el_del_contorno(self):
        cara = cara_del_ejemplo((100, 100, 400, 480), 0.9, (180, 240, 240, 260), (300, 240, 360, 260))
        for margen in (0.0, 0.25, 1.0):
            with self.subTest(margen=margen):
                r = en_lote([imagen()], detector_falso([cara]), ajustes_=ajustes(margen=margen, suavizado=0.0))
                ojos = json.loads(r["datos"])["imagenes"][0]["caras"][0]["ojos"]
                self.assertEqual([o["recuadro"] for o in ojos], [[180, 240, 240, 260], [300, 240, 360, 260]])
                self.assertIn("recuadro x=180 y=240 ancho=60 alto=20", r["informe"])

    def test_la_ventana_si_lleva_el_margen(self):
        cara = cara_del_ejemplo((100, 100, 400, 480), 0.9, (180, 240, 240, 260), (300, 240, 360, 260))
        sin = en_lote([imagen()], detector_falso([cara]), ajustes_=ajustes(margen=0.0, suavizado=0.0))
        con = en_lote([imagen()], detector_falso([cara]), ajustes_=ajustes(margen=0.5, suavizado=0.0))
        v0, v1 = sin["mascaras_por_cara"][0]["ventana"], con["mascaras_por_cara"][0]["ventana"]
        self.assertGreater(v1["ancho"], v0["ancho"])

    def test_el_ojo_aproximado_da_el_recuadro_de_su_ovalo_sin_margen(self):
        from _fabrica import ojo_solo_centro
        cara = cara_cruda(ojos=[ojo_solo_centro(190.0, 250.0), ojo_crudo(310, 250, 60, 20)])
        r0 = json.loads(en_lote([imagen()], detector_falso([cara]), ajustes_=ajustes(margen=0.0, suavizado=0.0))["datos"])
        r1 = json.loads(en_lote([imagen()], detector_falso([cara]), ajustes_=ajustes(margen=0.4, suavizado=0.0))["datos"])
        self.assertEqual(r0["imagenes"][0]["caras"][0]["ojos"][0]["recuadro"],
                         r1["imagenes"][0]["caras"][0]["ojos"][0]["recuadro"])


class H11_Formato_decimal_la_mitad_hacia_arriba(unittest.TestCase):
    def test_la_mitad_va_siempre_hacia_arriba(self):
        self.assertEqual(nucleo.formato_decimal(0.125, 2), "0,13")
        self.assertEqual(nucleo.formato_decimal(2.5, 0), "3")
        self.assertEqual(nucleo.formato_decimal(0.375, 2), "0,38")


class H12_Las_listas_del_json_se_quedan_como_estan(unittest.TestCase):
    def test_sangria_de_2_y_un_numero_por_linea(self):
        self.assertEqual(nucleo.serializar_datos({"r": [1, 2]}), '{\n  "r": [\n    1,\n    2\n  ]\n}')


if __name__ == "__main__":
    unittest.main()
