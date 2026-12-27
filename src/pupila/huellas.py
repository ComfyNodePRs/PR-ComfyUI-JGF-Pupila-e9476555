# SPDX-License-Identifier: GPL-3.0-or-later
"""Las huellas de los dos modelos y las huellas propias del usuario. Solo biblioteca estándar.

Aquí no se importa ni se carga ningún modelo: se mira un fichero, se calcula su huella SHA-256 y se decide si vale.
Todo lo que abre un fichero lo abre para leer.
"""
import codecs
import hashlib
import os
import re

NOMBRES = ("det_10g.onnx", "2d106det.onnx")
NOMBRE_DE_LAS_PROPIAS = "huellas_propias.txt"
TOPE_DE_LINEAS = 100
_TOPE_DE_BYTES_DE_LAS_PROPIAS = 65536

# Las huellas de serie: SHA-256 de los ficheros de buffalo_l con los que se probó Pupila. No están cotejadas con las oficiales de
# InsightFace: prueban que el fichero no ha cambiado, no que sea el oficial.
HUELLAS_DE_SERIE = {
    "det_10g.onnx": "5838F7FE053675B1C7A08B633DF49E7AF5495CEE0493C7DCF6697200B85B5B91",
    "2d106det.onnx": "F001B856447C413801EF5C42091ED0CD516FCD21F2D6B79635B1E733A7109DBF",
}


class ErrorDelModelo(Exception):
    """El modelo no se puede cargar (fichero, huella, telemetría o paquete que falta). Es un error de instalación."""


_HEXADECIMALES = frozenset("0123456789abcdefABCDEF")


def formato_de_bytes(n):
    """16923827 → «16 923 827» (espacio como separador de miles)."""
    return f"{n:,}".replace(",", " ")


# --- la huella de un fichero --------------------------------------------------------------------------------------

def huella_de_fichero(ruta):
    """(huella SHA-256 en mayúsculas, bytes leídos). Lee el fichero entero, en trozos, cada vez que se llama."""
    resumen = hashlib.sha256()
    leidos = 0
    with open(ruta, "rb") as fichero:
        while True:
            trozo = fichero.read(1 << 20)
            if not trozo:
                break
            resumen.update(trozo)
            leidos += len(trozo)
    return resumen.hexdigest().upper(), leidos


def examinar_fichero(carpeta, nombre):
    """(ruta, huella, tamaño) de `nombre` dentro de `carpeta`, o `ErrorDelModelo` con un mensaje propio por cada caso."""
    ruta = os.path.join(carpeta, nombre)
    if not os.path.lexists(ruta):
        raise ErrorDelModelo(f"Pupila no carga el modelo: falta {nombre} en {carpeta}. Pupila no descarga modelos: "
                             "pon tú ahí ese fichero.")
    if os.path.isdir(ruta):
        raise ErrorDelModelo(f"Pupila no carga el modelo: {ruta} es una carpeta y tendría que ser el fichero {nombre}.")
    try:
        vacio = os.path.getsize(ruta) == 0
        if not vacio:
            huella, tamano = huella_de_fichero(ruta)
    except PermissionError:
        raise ErrorDelModelo(f"Pupila no carga el modelo: no hay permiso para leer {ruta}.") from None
    except OSError as error:
        raise ErrorDelModelo(f"Pupila no carga el modelo: no se puede leer {ruta} ({error.strerror or error}).") from None
    if vacio:
        raise ErrorDelModelo(f"Pupila no carga el modelo: {ruta} está vacío (0 bytes).")
    return ruta, huella, tamano


# --- las huellas propias ----------------------------------------------------------------------------------------------

def leer_huellas_propias(texto, nombres_validos=NOMBRES, pasa_del_tope=False):
    """Lo que dice un `huellas_propias.txt`.

    Devuelve un diccionario: `validas` (lista de `{"nombre", "huella", "linea"}`, la huella en mayúsculas), `avisos` (lista de
    `(linea, motivo)` de las líneas que no cuentan), `leidas` (líneas con contenido entre las 100 primeras), `lineas` (las que
    tiene el texto que se le da), `truncado` (hay más de 100), `pasa_del_tope` (el fichero era de más de 64 KiB y solo se leyó
    una parte: lo dice quien llama) y `lineas_leidas` (las líneas enteras leídas, nunca más de 100: la N del aviso).
    """
    texto = texto.removeprefix("﻿")
    lineas = re.split(r"\r\n|\n|\r", texto)
    if lineas and lineas[-1] == "":
        lineas.pop()
    validas, avisos, leidas = [], [], 0
    for numero, linea in enumerate(lineas[:TOPE_DE_LINEAS], start=1):
        campos = linea.split("#", 1)[0].split()
        if not campos:
            continue
        leidas += 1
        motivo = None
        if len(campos) < 2:
            motivo = "faltan campos"
        elif len(campos) > 2:
            motivo = "sobran campos"
        elif campos[0] not in nombres_validos:
            motivo = "nombre que Pupila no carga"
        elif len(campos[1]) != 64:
            motivo = "la huella no tiene 64 caracteres"
        elif not set(campos[1]) <= _HEXADECIMALES:
            motivo = "la huella tiene caracteres que no son hexadecimales"
        if motivo is None:
            validas.append({"nombre": campos[0], "huella": campos[1].upper(), "linea": numero})
        else:
            avisos.append((numero, motivo))
    return {"validas": validas, "avisos": avisos, "leidas": leidas, "lineas": len(lineas),
            "truncado": len(lineas) > TOPE_DE_LINEAS, "pasa_del_tope": pasa_del_tope,
            "lineas_leidas": min(len(lineas), TOPE_DE_LINEAS)}


def leer_fichero_de_huellas_propias(carpeta):
    """(resultado de `leer_huellas_propias`, motivo): `(None, None)` si no existe (el caso normal); `(None, motivo)` si existe y
    no se puede leer; `(resultado, None)` si se leyó. Solo abre para leer."""
    ruta = os.path.join(carpeta, NOMBRE_DE_LAS_PROPIAS)
    if not os.path.lexists(ruta):
        return None, None
    if os.path.islink(ruta) and not os.path.exists(ruta):
        return None, "enlace simbólico roto"          # destino que no está, o enlace que vuelve sobre sí mismo
    if os.path.isdir(ruta):
        return None, "es una carpeta"
    try:
        with open(ruta, "rb") as fichero:
            datos = fichero.read(_TOPE_DE_BYTES_DE_LAS_PROPIAS + 1)      # un byte de más, para saber si el fichero se pasa
    except PermissionError:
        return None, "sin permiso de lectura"
    except OSError as error:
        return None, error.strerror or "error de lectura"
    pasa_del_tope = len(datos) > _TOPE_DE_BYTES_DE_LAS_PROPIAS
    datos = datos[:_TOPE_DE_BYTES_DE_LAS_PROPIAS]
    try:
        texto = codecs.getincrementaldecoder("utf-8-sig")().decode(datos, final=False)
    except UnicodeDecodeError:
        return None, "no es UTF-8"
    if pasa_del_tope:
        # La última línea quedó cortada por el tope: no se lee a medias (daría un aviso que el usuario no ha merecido).
        texto = texto[:max(texto.rfind("\n"), texto.rfind("\r")) + 1]
    return leer_huellas_propias(texto, NOMBRES, pasa_del_tope), None


def decidir_huella(nombre, hallada, de_serie, propias):
    """El veredicto sobre una huella: `{"veredicto": "correcta" | "propia" | "rechazada", "linea": número o None}`.

    `propias` es la lista de `{"nombre", "huella", "linea"}` válidas. Se suman a la de serie; si coincide la de serie, manda esa.
    """
    hallada = hallada.upper()
    if de_serie is not None and hallada == de_serie.upper():
        return {"veredicto": "correcta", "linea": None}
    for propia in propias:
        if propia["nombre"] == nombre and propia["huella"].upper() == hallada:
            return {"veredicto": "propia", "linea": propia["linea"]}
    return {"veredicto": "rechazada", "linea": None}
