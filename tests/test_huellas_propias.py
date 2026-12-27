# SPDX-License-Identifier: GPL-3.0-or-later
"""G26 a G38, I3, I5, L2 y L3: las huellas propias del usuario. Solo lectura: la carpeta del modelo no cambia nunca."""
import builtins
import os
import unittest
from pathlib import Path
from unittest import mock

import _ruta  # noqa: F401
from _modelo_falso import CONTENIDOS, carpeta_de_modelos, huella_de, instantanea, mundo, tabla_de_serie
from pupila import adaptador, huellas
from pupila.huellas import ErrorDelModelo, decidir_huella, leer_huellas_propias

DET, PUNTOS = "det_10g.onnx", "2d106det.onnx"
H1 = "A1B2C3D4E5F60718293A4B5C6D7E8F90A1B2C3D4E5F60718293A4B5C6D7E8F90"
H2 = "0123456789ABCDEF" * 4


def escribir_propias(carpeta, texto, codificacion="utf-8"):
    datos = texto if isinstance(texto, bytes) else texto.encode(codificacion)
    (Path(carpeta) / "huellas_propias.txt").write_bytes(datos)


def cargar(carpeta, de_serie=None):
    return adaptador.cargar_modelos(str(carpeta), tabla_de_serie() if de_serie is None else de_serie)


def serie_sin(nombre):
    """La tabla de serie de las pruebas, con ese fichero sin huella de serie (como si fuera otra copia del modelo)."""
    return {n: (None if n == nombre else h) for n, h in tabla_de_serie().items()}


class G26_Una_linea_buena(unittest.TestCase):
    def test_nombre_y_huella_de_64_en_mayusculas_o_minusculas_cuentan_con_su_linea(self):
        r = leer_huellas_propias(f"{DET} {H1}\n{PUNTOS} {H1.lower()}\n")
        self.assertEqual(r["validas"], [{"nombre": DET, "huella": H1, "linea": 1}, {"nombre": PUNTOS, "huella": H1, "linea": 2}])
        self.assertEqual((r["avisos"], r["leidas"], r["truncado"]), ([], 2, False))

    def test_el_numero_de_linea_cuenta_las_vacias_y_los_comentarios(self):
        r = leer_huellas_propias(f"# mi copia\n\n{DET} {H1}\n")
        self.assertEqual([v["linea"] for v in r["validas"]], [3])

    def test_las_huellas_mezclando_mayusculas_y_minusculas_valen(self):
        r = leer_huellas_propias(f"{DET} {'aB' * 32}\n")
        self.assertEqual(r["validas"][0]["huella"], "AB" * 32)


class G27_Lo_que_se_tolera(unittest.TestCase):
    def test_espacios_tabuladores_windows_bom_vacias_y_comentarios_todas_las_buenas_cuentan(self):
        texto = ("﻿# Mi copia de buffalo_l, 1-ene-2026\r\n"
                 "\r\n"
                 f"{DET}     {H1}\r\n"
                 f"{PUNTOS}\t{H2}\r\n"
                 f"   {DET}\t \t{H2}   \r\n"
                 f"{PUNTOS} {H1} # comentario detrás de la huella\r\n"
                 "   # comentario con sangría\r\n"
                 f"{DET} {H1}#pegado")
        r = leer_huellas_propias(texto)
        self.assertEqual([(v["nombre"], v["linea"]) for v in r["validas"]],
                         [(DET, 3), (PUNTOS, 4), (DET, 5), (PUNTOS, 6), (DET, 8)])
        self.assertEqual((r["avisos"], r["leidas"]), ([], 5))

    def test_finales_de_unix_y_el_bom_leido_del_fichero(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {H1}\n{PUNTOS} {H2}\n".encode("utf-8-sig"))
            propias, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertIsNone(motivo)
        self.assertEqual(len(propias["validas"]), 2)

    def test_un_fichero_vacio_o_solo_de_comentarios_no_tiene_lineas(self):
        for texto in ("", "\n\n", "# nada\n# más nada\n"):
            with self.subTest(texto=texto):
                r = leer_huellas_propias(texto)
                self.assertEqual((r["validas"], r["avisos"], r["leidas"]), ([], [], 0))


class G28_Una_linea_mala_por_cada_motivo(unittest.TestCase):
    def test_cada_motivo_da_su_numero_y_su_texto_y_las_demas_siguen_contando(self):
        texto = (f"{DET} {H1}\n"                      # 1 buena
                 f"{DET}\n"                           # 2 faltan campos
                 f"{DET} {H1} sobra\n"                # 3 sobran campos
                 f"otro.onnx {H1}\n"                  # 4 nombre que Pupila no carga
                 f"{PUNTOS} {H1[:63]}\n"              # 5 la huella no tiene 64 caracteres
                 f"{PUNTOS} {H1[:63]}ñ\n"        # 6 caracteres que no son hexadecimales (64 de largo)
                 f"{PUNTOS} {H2}\n")                  # 7 buena
        r = leer_huellas_propias(texto)
        self.assertEqual(r["avisos"], [(2, "faltan campos"), (3, "sobran campos"), (4, "nombre que Pupila no carga"),
                                        (5, "la huella no tiene 64 caracteres"),
                                        (6, "la huella tiene caracteres que no son hexadecimales")])
        self.assertEqual([v["linea"] for v in r["validas"]], [1, 7])
        self.assertEqual(r["leidas"], 7)

    def test_el_nombre_es_exacto_con_sus_mayusculas(self):
        r = leer_huellas_propias(f"DET_10G.ONNX {H1}\n")
        self.assertEqual(r["avisos"], [(1, "nombre que Pupila no carga")])

    def test_64_caracteres_pero_con_una_g_no_son_hexadecimales(self):
        r = leer_huellas_propias(f"{DET} {'G' * 64}\n")
        self.assertEqual(r["avisos"], [(1, "la huella tiene caracteres que no son hexadecimales")])

    def test_el_informe_da_su_linea(self):
        with carpeta_de_modelos(), mundo():
            texto = f"{PUNTOS} {H2}\n# nada\n{DET} {H1}\n{DET} {H1[:63]}\n"
            propias = leer_huellas_propias(texto)
            self.assertEqual(adaptador._linea_de_las_propias(propias, None),
                             "Huellas propias: 3 líneas leídas, 1 no cuenta (línea 4: la huella no tiene 64 caracteres)")
            texto = f"{PUNTOS} {H2}\n{DET} {H1}\n{DET}\n{DET} {H1[:5]}\n"
            self.assertEqual(adaptador._linea_de_las_propias(leer_huellas_propias(texto), None),
                             "Huellas propias: 4 líneas leídas, 2 no cuentan (línea 3: faltan campos; línea 4: la huella no tiene 64 caracteres)")
            self.assertEqual(adaptador._linea_de_las_propias(leer_huellas_propias(f"{DET} {H1}\n"), None),
                             "Huellas propias: 1 línea leída, todas cuentan")

    def test_el_fichero_con_lineas_malas_sigue_dando_las_buenas_al_cargar(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET}\n{DET} {huella_de(CONTENIDOS[DET])}\n")
            r = cargar(carpeta, serie_sin(DET))
        self.assertIn("Huellas propias: 2 líneas leídas, 1 no cuenta (línea 1: faltan campos)", r["entorno"])
        self.assertIn("huella propia, no verificada por Pupila (línea 2 de huellas_propias.txt)", r["entorno"][-2])


class G29_El_fichero_no_existe(unittest.TestCase):
    def test_solo_las_de_serie_sin_ningun_aviso_en_el_caso_bueno(self):
        with carpeta_de_modelos() as carpeta, mundo():
            antes = instantanea(carpeta)
            r = cargar(carpeta)
            self.assertEqual(instantanea(carpeta), antes)           # ni se crea
        self.assertEqual(len(r["entorno"]), 4)
        self.assertFalse([l for l in r["entorno"] if "propias" in l or "ATENCIÓN" in l])
        self.assertFalse((Path(carpeta) / "huellas_propias.txt").exists())

    def test_el_rechazo_dice_la_ruta_donde_iria_y_el_fichero_no_se_crea(self):
        with carpeta_de_modelos() as carpeta, mundo():
            cambiar = bytearray((carpeta / DET).read_bytes())
            cambiar[0] ^= 1
            (carpeta / DET).write_bytes(bytes(cambiar))
            antes = instantanea(carpeta)
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
            self.assertEqual(instantanea(carpeta), antes)
        self.assertIn(str(carpeta / "huellas_propias.txt"), str(e.exception))
        self.assertNotIn("Huellas propias leídas", str(e.exception))   # no hay fichero que leer


class G30_El_fichero_no_se_puede_leer(unittest.TestCase):
    def _con_serie_correcta(self, preparar, parche=None):
        with carpeta_de_modelos() as carpeta, mundo():
            preparar(carpeta)
            antes = instantanea(carpeta)
            if parche is None:
                r = cargar(carpeta)
            else:
                with parche(carpeta):
                    r = cargar(carpeta)
            self.assertEqual(instantanea(carpeta), antes)
        return r

    def test_una_carpeta_con_ese_nombre(self):
        r = self._con_serie_correcta(lambda c: (c / "huellas_propias.txt").mkdir())
        self.assertIn("Huellas propias: no se pudo leer (es una carpeta)", r["entorno"])
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)

    def test_sin_permiso_de_lectura(self):
        def parche(carpeta):
            real = builtins.open

            def abrir(fichero, *a, **k):
                if str(fichero).endswith("huellas_propias.txt"):
                    raise PermissionError(13, "Permission denied")
                return real(fichero, *a, **k)
            return mock.patch("builtins.open", abrir)
        r = self._con_serie_correcta(lambda c: escribir_propias(c, f"{DET} {H1}\n"), parche)
        self.assertIn("Huellas propias: no se pudo leer (sin permiso de lectura)", r["entorno"])
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)

    def test_no_es_utf_8(self):
        r = self._con_serie_correcta(lambda c: escribir_propias(c, "# caf\xe9\n".encode("latin-1") + f"{DET} {H1}\n".encode()))
        self.assertIn("Huellas propias: no se pudo leer (no es UTF-8)", r["entorno"])
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)

    def test_ninguna_linea_cuenta_si_no_se_pudo_leer_ni_la_buena(self):
        # Con la huella de serie MAL y la propia buena en un fichero que no es UTF-8: no hay propias → rechazo.
        with carpeta_de_modelos() as carpeta, mundo() as m:
            escribir_propias(carpeta, b"\xff\xfe" + f"{DET} {huella_de(CONTENIDOS[DET])}\n".encode())
            with self.assertRaises(ErrorDelModelo):
                cargar(carpeta, serie_sin(DET))
            self.assertEqual(m.llamadas_a_get_model, [])


class G30b_Otros_fallos_de_lectura(unittest.TestCase):
    def test_un_error_de_entrada_salida_se_dice_con_su_texto(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {H1}\n")
            real = builtins.open

            def abrir(fichero, *a, **k):
                if str(fichero).endswith("huellas_propias.txt"):
                    raise OSError(5, "Input/output error")
                return real(fichero, *a, **k)

            with mock.patch("builtins.open", abrir):
                propias, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertEqual((propias, motivo), (None, "Input/output error"))

    def test_un_error_sin_texto_tiene_uno_de_reserva(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {H1}\n")
            real = builtins.open

            def abrir(fichero, *a, **k):
                if str(fichero).endswith("huellas_propias.txt"):
                    raise OSError()
                return real(fichero, *a, **k)

            with mock.patch("builtins.open", abrir):
                self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, "error de lectura"))

    def test_un_error_al_leer_un_modelo_dice_cual_es_y_no_es_de_permisos(self):
        with carpeta_de_modelos() as carpeta, mundo():
            real = builtins.open

            def abrir(fichero, *a, **k):
                if str(fichero).endswith(DET):
                    raise OSError(5, "Input/output error")
                return real(fichero, *a, **k)

            with mock.patch("builtins.open", abrir), self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
        self.assertIn("(Input/output error).", str(e.exception))
        self.assertIn(DET, str(e.exception))
        self.assertNotIn("permiso", str(e.exception))

    def test_una_huella_con_los_22_caracteres_hexadecimales_distintos_vale(self):
        huella = ("0123456789abcdefABCDEF" * 3)[:64]
        self.assertEqual(set(huella), set("0123456789abcdefABCDEF"))
        r = leer_huellas_propias(f"{DET} {huella}\n")
        self.assertEqual((len(r["validas"]), r["avisos"]), (1, []))

    def test_un_caracter_de_dos_bytes_cortado_por_el_tope_de_lectura_no_es_un_fichero_que_no_es_utf_8(self):
        primera = f"{DET} {H1}\n"
        relleno = "#" * (65536 - len(primera.encode()) - 1)
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, primera + relleno + "é\n")
            propias, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertIsNone(motivo)
        self.assertEqual([v["linea"] for v in propias["validas"]], [1])


class G31_a_G34_Que_huella_manda(unittest.TestCase):
    def test_G31_coincide_con_una_propia_distinta_de_la_de_serie_carga_con_atencion(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"# otra copia\n{DET} {huella_de(CONTENIDOS[DET])}\n")
            r = cargar(carpeta, serie_sin(DET))
        modelo = r["entorno"][-2]
        self.assertIn("det_10g.onnx (", modelo)
        self.assertIn("huella propia, no verificada por Pupila (línea 2 de huellas_propias.txt)", modelo)
        self.assertIn("2d106det.onnx (", modelo)
        self.assertEqual(modelo.count("huella correcta"), 1)
        self.assertEqual(r["entorno"][-1], "ATENCIÓN: la huella de det_10g.onnx no es la de serie")

    def test_G31_la_de_serie_distinta_y_otra_valida_tambien_es_propia(self):
        mala = {DET: "F" * 64, PUNTOS: tabla_de_serie()[PUNTOS]}
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {huella_de(CONTENIDOS[DET])}\n")
            r = cargar(carpeta, mala)
        self.assertIn("(línea 1 de huellas_propias.txt)", r["entorno"][-2])

    def test_G32_coincide_con_la_de_serie_y_hay_una_propia_distinta_carga_como_correcta_sin_mencionarla(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {H1}\n")
            r = cargar(carpeta)
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)
        texto = "\n".join(r["entorno"])
        self.assertNotIn("no verificada", texto)
        self.assertNotIn("ATENCIÓN", texto)

    def test_G33_una_propia_igual_a_la_de_serie_carga_como_la_de_serie_sin_aviso(self):
        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {tabla_de_serie()[DET]}\n")
            r = cargar(carpeta)
        texto = "\n".join(r["entorno"])
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)
        self.assertNotIn("no verificada", texto)
        self.assertNotIn("ATENCIÓN", texto)

    def test_G34_ni_serie_ni_propia_rechaza_con_la_ruta_y_n_validas_sin_cargar_nada(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            escribir_propias(carpeta, f"{DET} {H1}\n{PUNTOS} {H2}\n{DET}\n")
            cambiar = bytearray((carpeta / DET).read_bytes())
            cambiar[3] ^= 0x10
            (carpeta / DET).write_bytes(bytes(cambiar))
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta)
            self.assertEqual(m.llamadas_a_get_model, [])
            self.assertEqual(m.eventos, [])
        texto = str(e.exception)
        self.assertTrue(texto.startswith("Pupila no carga el modelo: la huella de det_10g.onnx no coincide."))
        self.assertIn(str(carpeta / "huellas_propias.txt"), texto)
        self.assertTrue(texto.endswith("Huellas propias leídas: 2 válidas"))

    def test_decidir_huella_directa(self):
        propias = [{"nombre": DET, "huella": H1, "linea": 4}, {"nombre": PUNTOS, "huella": H2, "linea": 5}]
        self.assertEqual(decidir_huella(DET, H1.lower(), H2, propias), {"veredicto": "propia", "linea": 4})
        self.assertEqual(decidir_huella(DET, H2.lower(), H2, propias), {"veredicto": "correcta", "linea": None})
        self.assertEqual(decidir_huella(DET, H2, None, propias), {"veredicto": "rechazada", "linea": None})  # la H2 es de otro fichero
        self.assertEqual(decidir_huella(PUNTOS, H1, None, propias), {"veredicto": "rechazada", "linea": None})
        self.assertEqual(decidir_huella(DET, "0" * 64, None, []), {"veredicto": "rechazada", "linea": None})


class G35_Pupila_no_escribe(unittest.TestCase):
    def test_la_carpeta_queda_identica_byte_a_byte_tras_todos_los_escenarios(self):
        def escenarios():
            yield "sin fichero", None, None, tabla_de_serie()
            yield "buenas y malas", f"{DET} {H1}\n{PUNTOS}\n# x\n{DET} {H2} sobra\n", None, tabla_de_serie()
            yield "propia que coincide", f"{DET} {huella_de(CONTENIDOS[DET])}\n", None, serie_sin(DET)
            yield "ni una ni otra", f"{DET} {H1}\n", "rechazo", tabla_de_serie()
            yield "no utf-8", b"\xff\xfe\x00", None, tabla_de_serie()
            yield "130 líneas", "\n".join([f"{DET} {H1}"] * 130), None, tabla_de_serie()
        for nombre, propias, rechazo, serie in escenarios():
            with self.subTest(escenario=nombre), carpeta_de_modelos() as carpeta, mundo():
                if propias is not None:
                    escribir_propias(carpeta, propias)
                if rechazo:
                    (carpeta / DET).write_bytes(b"otro contenido")
                antes = instantanea(carpeta)
                try:
                    cargar(carpeta, serie)
                except ErrorDelModelo:
                    pass
                self.assertEqual(instantanea(carpeta), antes)

    def test_un_directorio_de_propias_tampoco_se_toca(self):
        with carpeta_de_modelos() as carpeta, mundo():
            (carpeta / "huellas_propias.txt").mkdir()
            antes = instantanea(carpeta)
            cargar(carpeta)
            self.assertEqual(instantanea(carpeta), antes)

    def test_el_modo_de_apertura_de_todo_lo_que_se_abre_es_lectura(self):
        modos = []
        real = builtins.open

        def apuntando(fichero, modo="r", *a, **k):
            if "buffalo_l" in str(fichero):
                modos.append(modo)
            return real(fichero, modo, *a, **k)

        with carpeta_de_modelos() as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {H1}\n")
            with mock.patch("builtins.open", apuntando):
                cargar(carpeta)
        self.assertTrue(modos)
        self.assertEqual(set(modos), {"rb"})


class G36_El_tope_de_100_lineas(unittest.TestCase):
    def test_solo_cuentan_las_100_primeras_y_el_informe_lo_dice(self):
        lineas = [f"# línea {k}" for k in range(1, 100)] + [f"{DET} {H1}"] + [f"{DET} {H2}"] * 30
        r = leer_huellas_propias("\n".join(lineas))
        self.assertEqual([v["linea"] for v in r["validas"]], [100])
        self.assertEqual((r["lineas"], r["truncado"], r["leidas"]), (130, True, 1))
        self.assertIn("Solo se leen las 100 primeras líneas; el fichero tiene 130", adaptador._linea_de_las_propias(r, None))

    def test_una_huella_buena_en_la_linea_101_no_vale(self):
        texto = "\n".join(["# relleno"] * 100 + [f"{DET} {huella_de(CONTENIDOS[DET])}"])
        with carpeta_de_modelos() as carpeta, mundo() as m:
            escribir_propias(carpeta, texto)
            with self.assertRaises(ErrorDelModelo):
                cargar(carpeta, serie_sin(DET))
            self.assertEqual(m.llamadas_a_get_model, [])

    def test_con_exactamente_100_no_hay_aviso(self):
        r = leer_huellas_propias("\n".join([f"{DET} {H1}"] * 100))
        self.assertFalse(r["truncado"])
        self.assertNotIn("primeras", adaptador._linea_de_las_propias(r, None))


class G37_Todo_o_nada_con_propias(unittest.TestCase):
    def test_el_detector_coincide_con_una_propia_y_los_106_puntos_con_nada_rechaza_y_no_carga_ninguno(self):
        with carpeta_de_modelos() as carpeta, mundo() as m:
            escribir_propias(carpeta, f"{DET} {huella_de(CONTENIDOS[DET])}\n")
            cambiar = bytearray((carpeta / PUNTOS).read_bytes())
            cambiar[7] ^= 0x04
            (carpeta / PUNTOS).write_bytes(bytes(cambiar))
            with self.assertRaises(ErrorDelModelo) as e:
                cargar(carpeta, serie_sin(DET))
            self.assertEqual(m.llamadas_a_get_model, [])
            self.assertEqual(m.eventos, [])
        self.assertIn("la huella de 2d106det.onnx no coincide", str(e.exception))
        self.assertIn("Huellas propias leídas: 1 válidas", str(e.exception))


class G38_Dos_propias_para_el_mismo_fichero(unittest.TestCase):
    def test_las_dos_valen_y_el_informe_dice_la_linea_que_coincidio(self):
        real = huella_de(CONTENIDOS[DET])
        for texto, linea in ((f"{DET} {real}\n{DET} {H1}\n", 1), (f"{DET} {H1}\n# x\n{DET} {real}\n", 3)):
            with self.subTest(linea=linea), carpeta_de_modelos() as carpeta, mundo():
                escribir_propias(carpeta, texto)
                r = cargar(carpeta, serie_sin(DET))
                self.assertIn(f"(línea {linea} de huellas_propias.txt)", r["entorno"][-2])
        # y la otra también valdría para otro fichero que tuviera su contenido
        with carpeta_de_modelos(contenidos={DET: b"otro detector", PUNTOS: CONTENIDOS[PUNTOS]}) as carpeta, mundo():
            escribir_propias(carpeta, f"{DET} {real}\n{DET} {huella_de(b'otro detector')}\n")
            r = cargar(carpeta, serie_sin(DET))
            self.assertIn("(línea 2 de huellas_propias.txt)", r["entorno"][-2])


HUELLA = "A" * 64


def _fichero_de(carpeta, lineas, relleno_hasta=None):
    ruta = Path(carpeta) / "huellas_propias.txt"
    datos = "".join(l + "\n" for l in lineas).encode("utf-8")
    if relleno_hasta is not None:
        datos += b"#" * (relleno_hasta - len(datos))
    ruta.write_bytes(datos)
    return ruta


class L2_Mas_de_64_KiB(unittest.TestCase):
    TOPE = 64 * 1024
    VALIDA = f"det_10g.onnx {HUELLA}"

    def test_justo_64_KiB_se_lee_entero_y_no_se_avisa(self):
        with carpeta_de_modelos() as carpeta:
            _fichero_de(carpeta, [self.VALIDA], relleno_hasta=self.TOPE)
            r, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertIsNone(motivo)
        self.assertFalse(r["pasa_del_tope"])

    def test_un_byte_de_mas_y_se_avisa(self):
        with carpeta_de_modelos() as carpeta:
            _fichero_de(carpeta, [self.VALIDA], relleno_hasta=self.TOPE + 1)
            r, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertTrue(r["pasa_del_tope"])

    def test_la_linea_cortada_por_el_tope_no_cuenta_ni_da_aviso(self):
        with carpeta_de_modelos() as carpeta:
            ruta = Path(carpeta) / "huellas_propias.txt"
            ruta.write_bytes((self.VALIDA + "\n").encode() + b"2d106det.onnx " + b"B" * 70000 + b"\n")
            r, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertEqual([v["nombre"] for v in r["validas"]], ["det_10g.onnx"])
        self.assertEqual(r["avisos"], [])
        self.assertEqual((r["leidas"], r["lineas_leidas"]), (1, 1))

    def test_un_caracter_de_dos_bytes_cortado_por_el_tope_no_rompe_nada(self):
        with carpeta_de_modelos() as carpeta:
            ruta = Path(carpeta) / "huellas_propias.txt"
            ruta.write_bytes((self.VALIDA + "\n").encode() + ("# " + "ñ" * 40000 + "\n").encode())
            r, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertIsNone(motivo)
        self.assertTrue(r["pasa_del_tope"])

    def test_n_son_las_lineas_leidas_nunca_mas_de_cien(self):
        with carpeta_de_modelos() as carpeta:
            _fichero_de(carpeta, [self.VALIDA] + ["# " + "x" * 62] * 2000)
            r, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertTrue(r["pasa_del_tope"])
        self.assertEqual(r["lineas_leidas"], 100)

    def test_sin_ninguna_linea_entera_n_es_cero(self):
        with carpeta_de_modelos() as carpeta:
            (Path(carpeta) / "huellas_propias.txt").write_bytes(b"#" * 70000)
            r, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertEqual((r["lineas_leidas"], r["validas"], r["avisos"]), (0, [], []))

    def test_el_mensaje_del_usuario_dice_cuantas_se_leyeron_y_que_el_resto_no_se_lee(self):
        casos = (([self.VALIDA], self.TOPE + 5, ("Huellas propias: 1 línea leída, todas cuentan. "
                                                 "Se leyó 1 línea; el fichero pasa de 64 KiB y el resto no se lee")),
                 ([self.VALIDA] + ["# " + "x" * 62] * 2000, None, ("Huellas propias: 1 línea leída, todas cuentan. "
                                                                   "Se leyeron 100 líneas; el fichero pasa de 64 KiB y el resto no se lee")))
        for lineas, relleno, esperado in casos:
            with self.subTest(esperado[-60:]), carpeta_de_modelos() as carpeta, mundo():
                _fichero_de(carpeta, lineas, relleno_hasta=relleno)
                propias, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
                linea = adaptador._linea_de_las_propias(propias, None)
                entorno = adaptador.cargar_modelos(str(carpeta), tabla_de_serie())["entorno"]
            self.assertEqual(linea, esperado)
            self.assertIn(esperado, entorno)
            self.assertNotIn("el fichero tiene", linea)

    def test_sin_pasarse_del_tope_el_mensaje_de_mas_de_cien_lineas_sigue_igual(self):
        with carpeta_de_modelos() as carpeta:
            _fichero_de(carpeta, [self.VALIDA] + ["#"] * 150)
            propias, _ = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertFalse(propias["pasa_del_tope"])
        self.assertTrue(adaptador._linea_de_las_propias(propias, None).endswith("Solo se leen las 100 primeras líneas; el fichero tiene 151"))


class L3_Enlace_simbolico_roto(unittest.TestCase):
    def _enlace(self, carpeta, destino):
        try:
            os.symlink(str(destino), str(Path(carpeta) / "huellas_propias.txt"))
        except (OSError, NotImplementedError, AttributeError) as error:
            self.skipTest(f"este sistema no deja crear enlaces simbólicos ({error})")

    def test_roto_el_motivo_es_enlace_simbolico_roto(self):
        with carpeta_de_modelos() as carpeta:
            self._enlace(carpeta, Path(carpeta) / "no-esta")
            self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, "enlace simbólico roto"))

    def test_un_enlace_a_si_mismo_tambien_esta_roto(self):
        with carpeta_de_modelos() as carpeta:
            self._enlace(carpeta, Path(carpeta) / "huellas_propias.txt")
            self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, "enlace simbólico roto"))

    def test_un_enlace_bueno_se_lee_como_un_fichero(self):
        with carpeta_de_modelos() as carpeta:
            real = _fichero_de(carpeta, [f"det_10g.onnx {HUELLA}"])
            real.rename(Path(carpeta) / "otro.txt")
            self._enlace(carpeta, Path(carpeta) / "otro.txt")
            r, motivo = huellas.leer_fichero_de_huellas_propias(str(carpeta))
        self.assertIsNone(motivo)
        self.assertEqual(len(r["validas"]), 1)

    def test_un_enlace_a_una_carpeta_sigue_siendo_una_carpeta(self):
        with carpeta_de_modelos() as carpeta:
            self._enlace(carpeta, carpeta)
            self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, "es una carpeta"))

    def test_el_usuario_ve_la_linea_con_el_motivo_nuevo(self):
        with carpeta_de_modelos() as carpeta, mundo():
            self._enlace(carpeta, Path(carpeta) / "no-esta")
            r = adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
        self.assertIn("Huellas propias: no se pudo leer (enlace simbólico roto)", r["entorno"])


class I3_El_tope_de_64_KiB(unittest.TestCase):
    def test_el_tope_es_de_64_KiB_y_100_lineas(self):
        self.assertEqual(huellas._TOPE_DE_BYTES_DE_LAS_PROPIAS, 64 * 1024)
        self.assertEqual(huellas.TOPE_DE_LINEAS, 100)


class I5_El_enlace_roto(unittest.TestCase):
    def _enlace_roto(self, carpeta):
        try:
            os.symlink(str(carpeta / "no-existe-el-destino.txt"), str(carpeta / "huellas_propias.txt"))
        except (OSError, NotImplementedError, AttributeError) as error:
            self.skipTest(f"este sistema no deja crear enlaces simbólicos ({error})")

    def test_el_motivo_es_enlace_simbolico_roto(self):
        with carpeta_de_modelos() as carpeta:
            self._enlace_roto(carpeta)
            self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, "enlace simbólico roto"))

    def test_el_usuario_ve_la_linea_de_no_se_pudo_leer_y_el_nodo_sigue_con_las_de_serie(self):
        with carpeta_de_modelos() as carpeta, mundo():
            self._enlace_roto(carpeta)
            r = adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
        self.assertIn("Huellas propias: no se pudo leer (enlace simbólico roto)", r["entorno"])
        self.assertEqual(r["entorno"][-1].count("huella correcta"), 2)

    def test_un_enlace_roto_no_se_toma_por_un_fichero_que_no_existe(self):
        with carpeta_de_modelos() as carpeta:
            self.assertEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, None))
            self._enlace_roto(carpeta)
            self.assertNotEqual(huellas.leer_fichero_de_huellas_propias(str(carpeta)), (None, None))

    def test_el_enlace_roto_no_se_toca(self):
        with carpeta_de_modelos() as carpeta, mundo():
            self._enlace_roto(carpeta)
            destino = os.readlink(str(carpeta / "huellas_propias.txt"))
            adaptador.cargar_modelos(str(carpeta), tabla_de_serie())
            self.assertTrue(os.path.islink(str(carpeta / "huellas_propias.txt")))
            self.assertEqual(os.readlink(str(carpeta / "huellas_propias.txt")), destino)
            self.assertFalse(os.path.exists(destino))


if __name__ == "__main__":
    unittest.main()
