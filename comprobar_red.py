# SPDX-License-Identifier: GPL-3.0-or-later
"""comprobar_red.py · el vigilante de red de Pupila.

Qué hace: pone en el lugar de las funciones con que un programa de Python sale a la red unos envoltorios que **apuntan cada
intento** (qué función, a qué destino, quién la llamó y las cinco últimas llamadas) y **lo impiden**. Después importa el adaptador de
Pupila, carga el modelo y detecta una imagen. Al acabar escribe un resumen en pantalla.

Qué vigila: `socket.socket.connect`, `socket.socket.connect_ex`, `socket.create_connection`, `socket.getaddrinfo` y
`urllib.request.urlopen`. No ve lo que haga un módulo escrito en C (`onnxruntime`), un subproceso o `ctypes`, ni quien guardó antes
una copia de esas funciones (`from urllib.request import urlopen` hecho antes de lanzar esto).

Cómo se lanza: con el Python con el que arranca tu ComfyUI, desde la carpeta de Pupila:

    <python de ComfyUI> comprobar_red.py --comfyui "<carpeta de ComfyUI>" --imagen "<imagen.png>"

Con `--original "<carpeta de otro nodo>"` carga antes, y también vigilado, otro nodo que use `insightface`.
Código de salida: 0 si no hubo ningún intento; 1 si hubo alguno; 2 si no se pudo hacer la pasada (el motivo sale en pantalla).
No escribe ningún fichero: ni resultados, ni registros, ni cachés de Python.
"""
import sys

sys.dont_write_bytecode = True      # el paquete se importa desde aquí: que no deje `__pycache__` junto a su código

import argparse
import errno
import importlib
import importlib.util
import os
import socket
import struct
import sysconfig
import urllib.error
import urllib.request
import zlib

ULTIMAS_LLAMADAS = 5
MENSAJE_DE_IMPEDIDO = "comprobar_red.py impidió este intento de conexión"
VARIABLE = "NO_ALBUMENTATIONS_UPDATE"
CARPETA_DEL_MODELO = ("models", "insightface", "models", "buffalo_l")      # dentro de la carpeta de ComfyUI
SUELO = 0.5                         # la puntuación mínima de una cara, la de partida del nodo


# --- el vigilante ---------------------------------------------------------------------------------------------------------

def _destino(direccion):
    """El destino de una conexión como texto: `host:puerto` si es una dirección de socket; lo demás, tal cual."""
    if isinstance(direccion, tuple) and len(direccion) >= 2:
        return f"{direccion[0]}:{direccion[1]}"
    return repr(direccion)


def _normal(ruta):
    return os.path.normcase(ruta).replace("\\", "/")


def _es_de_la_biblioteca_estandar(ruta, ignorar):
    """¿Está `ruta` bajo alguna carpeta de `ignorar` (la biblioteca estándar o este mismo script)? Lo instalado con `pip` vive
    dentro de la carpeta de la biblioteca estándar en el Python de Windows: eso no cuenta como estándar."""
    r = _normal(ruta)
    if "/site-packages/" in r or "/dist-packages/" in r:
        return False
    return any(r == _normal(base) or r.startswith(_normal(base).rstrip("/") + "/") for base in ignorar)


def _nombre_del_origen(ruta):
    """De quién es `ruta`: manda la última carpeta conocida. La de este programa es de Pupila, se llame como se llame. Un paquete
    instalado en un entorno que vive dentro de ella es de ese paquete, y no de Pupila."""
    la_mia = _normal(os.path.dirname(os.path.abspath(__file__)))
    partes = ruta.replace("\\", "/").split("/")
    for i in range(len(partes) - 2, -1, -1):
        carpeta = partes[i].lower()
        if carpeta == "pupila" or _normal("/".join(partes[:i + 1])) == la_mia:
            return "Pupila"
        if carpeta in ("site-packages", "dist-packages", "custom_nodes"):
            return partes[i + 1].removesuffix(".py")
    base = partes[-1]
    if base == "__init__.py" and len(partes) > 1:
        return partes[-2]
    return base.removesuffix(".py")


def origen_de(marcos, ignorar=()):
    """Quién llamó: el marco más reciente que no es de la biblioteca estándar ni del propio vigilante. `marcos` son
    `(ruta, línea, función)`, del más antiguo al más reciente. Devuelve `{"nombre", "ruta", "linea", "funcion"}`."""
    for ruta, linea, funcion in reversed(marcos):
        if not _es_de_la_biblioteca_estandar(ruta, ignorar):
            return {"nombre": _nombre_del_origen(ruta), "ruta": ruta, "linea": linea, "funcion": funcion}
    return {"nombre": "desconocido", "ruta": "", "linea": 0, "funcion": ""}


def acortar_ruta(ruta, raices):
    """`ruta` con su raíz cambiada por la etiqueta de `raices` (lista de `(carpeta, etiqueta)`): el resumen se puede
    compartir y no tiene que llevar la carpeta personal de nadie. Gana la raíz más larga."""
    r = ruta.replace("\\", "/")
    for base, etiqueta in sorted(raices, key=lambda par: -len(par[0])):
        b = base.replace("\\", "/").rstrip("/")
        if b and (_normal(r) == _normal(b) or _normal(r).startswith(_normal(b) + "/")):
            return etiqueta + r[len(b):]
    return r


def acortar_texto(texto, raices):
    """`texto` con cada aparición de cada carpeta de `raices` cambiada por su etiqueta (con las barras de Windows o las de Unix):
    los mensajes del adaptador llevan la ruta del modelo, y el resumen se puede compartir."""
    for base, etiqueta in sorted(raices, key=lambda par: -len(par[0])):
        b = base.rstrip("/\\")
        if b:
            texto = texto.replace(b, etiqueta).replace(b.replace("\\", "/"), etiqueta)
    return texto


class Vigilante:
    """Apunta cada intento de conexión y lo impide. `intentos` es la lista, en orden, de
    `{"numero", "funcion", "destino", "origen", "ultimas"}`."""

    def __init__(self, ultimas=ULTIMAS_LLAMADAS):
        self.ultimas = ultimas
        self.intentos = []
        self.ignorar = tuple(p for p in {sysconfig.get_paths().get("stdlib"), sysconfig.get_paths().get("platstdlib")} if p) \
            + (os.path.abspath(__file__),)
        self._originales = None

    def _apuntar(self, funcion, destino):
        # Se llama directamente desde un envoltorio: dos marcos (este y el del envoltorio) no cuentan.
        marcos, marco = [], sys._getframe(2)
        while marco is not None:
            marcos.append((marco.f_code.co_filename, marco.f_lineno, marco.f_code.co_name))
            marco = marco.f_back
        marcos.reverse()
        self.intentos.append({"numero": len(self.intentos) + 1, "funcion": funcion, "destino": destino,
                              "origen": origen_de(marcos, self.ignorar), "ultimas": marcos[-self.ultimas:]})

    def instalar(self):
        if self._originales is not None:
            return
        self._originales = {"connect": socket.socket.connect, "connect_ex": socket.socket.connect_ex,
                            "create_connection": socket.create_connection, "getaddrinfo": socket.getaddrinfo,
                            "urlopen": urllib.request.urlopen}
        vigilante = self

        def connect(sock, direccion, *args, **kw):
            vigilante._apuntar("socket.socket.connect", _destino(direccion))
            raise ConnectionRefusedError(errno.ECONNREFUSED, MENSAJE_DE_IMPEDIDO)

        def connect_ex(sock, direccion, *args, **kw):
            vigilante._apuntar("socket.socket.connect_ex", _destino(direccion))
            return errno.ECONNREFUSED

        def create_connection(direccion, *args, **kw):
            vigilante._apuntar("socket.create_connection", _destino(direccion))
            raise ConnectionRefusedError(errno.ECONNREFUSED, MENSAJE_DE_IMPEDIDO)

        def getaddrinfo(host, port, *args, **kw):
            vigilante._apuntar("socket.getaddrinfo", f"{host}:{port}")
            raise socket.gaierror(socket.EAI_NONAME, MENSAJE_DE_IMPEDIDO)

        def urlopen(url, *args, **kw):
            vigilante._apuntar("urllib.request.urlopen", str(getattr(url, "full_url", url)))
            raise urllib.error.URLError(MENSAJE_DE_IMPEDIDO)

        socket.socket.connect, socket.socket.connect_ex = connect, connect_ex
        socket.create_connection, socket.getaddrinfo, urllib.request.urlopen = create_connection, getaddrinfo, urlopen

    def quitar(self):
        if self._originales is None:
            return
        o, self._originales = self._originales, None
        socket.socket.connect, socket.socket.connect_ex = o["connect"], o["connect_ex"]
        socket.create_connection, socket.getaddrinfo, urllib.request.urlopen = o["create_connection"], o["getaddrinfo"], o["urlopen"]

    def __enter__(self):
        self.instalar()
        return self

    def __exit__(self, *exc):
        self.quitar()
        return False


# --- la imagen: un lector de PNG de biblioteca estándar --------------------------------------------------------------------

def _desfiltrar(crudo, ancho, alto, bpp):
    """Las filas de un PNG sin entrelazar, ya sin filtro."""
    paso = ancho * bpp
    if len(crudo) != alto * (paso + 1):
        raise ValueError("El PNG está cortado o dañado: los datos no tienen el tamaño que dice su cabecera.")
    filas, anterior = [], bytearray(paso)
    for y in range(alto):
        inicio = y * (paso + 1)
        tipo, fila = crudo[inicio], bytearray(crudo[inicio + 1: inicio + 1 + paso])
        if tipo == 1:
            for i in range(bpp, paso):
                fila[i] = (fila[i] + fila[i - bpp]) & 255
        elif tipo == 2:
            for i in range(paso):
                fila[i] = (fila[i] + anterior[i]) & 255
        elif tipo == 3:
            for i in range(paso):
                a = fila[i - bpp] if i >= bpp else 0
                fila[i] = (fila[i] + ((a + anterior[i]) >> 1)) & 255
        elif tipo == 4:
            for i in range(paso):
                a = fila[i - bpp] if i >= bpp else 0
                b = anterior[i]
                c = anterior[i - bpp] if i >= bpp else 0
                p = a + b - c
                pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
                fila[i] = (fila[i] + (a if pa <= pb and pa <= pc else b if pb <= pc else c)) & 255
        elif tipo != 0:
            raise ValueError(f"El PNG usa un filtro que no existe ({tipo}).")
        filas.append(fila)
        anterior = fila
    return filas


def leer_png(ruta):
    """`(ancho, alto, datos)` de un PNG de 8 bits sin entrelazar: `datos` son `ancho × alto × 3` bytes, en RGB (el alfa se quita).
    Con cualquier otra cosa lanza `ValueError` con el motivo, en castellano."""
    try:
        with open(ruta, "rb") as fichero:
            bruto = fichero.read()
    except OSError as error:
        raise ValueError(f"No se puede abrir la imagen {ruta}: {error.strerror or error}") from None
    if bruto[:3] == b"\xff\xd8\xff":
        raise ValueError("La imagen es un JPEG: convierte la imagen a PNG (este script solo lee PNG de 8 bits sin entrelazar).")
    if bruto[:8] != b"\x89PNG\r\n\x1a\n":
        raise ValueError("La imagen no es un PNG: convierte la imagen a PNG (este script solo lee PNG de 8 bits sin entrelazar).")
    posicion, cabecera, paleta, datos = 8, None, None, b""
    while posicion + 12 <= len(bruto):
        largo, tipo = struct.unpack(">I4s", bruto[posicion: posicion + 8])
        cuerpo = bruto[posicion + 8: posicion + 8 + largo]
        suma = bruto[posicion + 8 + largo: posicion + 12 + largo]
        if len(cuerpo) != largo or len(suma) != 4:
            raise ValueError("El PNG está cortado.")
        if struct.unpack(">I", suma)[0] != zlib.crc32(tipo + cuerpo) & 0xFFFFFFFF:
            raise ValueError("El PNG está dañado: la suma de comprobación de un trozo no coincide.")
        if tipo == b"IHDR":
            cabecera = struct.unpack(">IIBBBBB", cuerpo)
        elif tipo == b"PLTE":
            paleta = [tuple(cuerpo[i: i + 3]) for i in range(0, len(cuerpo), 3)]
        elif tipo == b"IDAT":
            datos += cuerpo
        elif tipo == b"IEND":
            break
        posicion += 12 + largo
    else:
        raise ValueError("El PNG está cortado.")
    if cabecera is None:
        raise ValueError("El PNG no tiene cabecera.")
    ancho, alto, profundidad, tipo_de_color, _compresion, _filtro, entrelazado = cabecera
    if profundidad != 8:
        raise ValueError(f"Este script solo lee PNG de 8 bits por canal (la imagen es de {profundidad}): convierte la imagen a PNG de 8 bits.")
    if entrelazado:
        raise ValueError("Este script no lee PNG entrelazados: guarda la imagen sin entrelazar.")
    canales = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}.get(tipo_de_color)
    if canales is None:
        raise ValueError(f"El PNG tiene un tipo de color que no existe ({tipo_de_color}).")
    if tipo_de_color == 3 and not paleta:
        raise ValueError("El PNG usa paleta y no la trae.")
    try:
        crudo = zlib.decompress(datos)
    except zlib.error:
        raise ValueError("El PNG está dañado: sus datos no se pueden descomprimir.") from None
    salida = bytearray()
    for fila in _desfiltrar(crudo, ancho, alto, canales):
        rgb = bytearray(ancho * 3)
        if tipo_de_color in (2, 6):
            rgb[0::3], rgb[1::3], rgb[2::3] = fila[0::canales], fila[1::canales], fila[2::canales]
        elif tipo_de_color in (0, 4):
            gris = fila[0::canales]
            rgb[0::3] = rgb[1::3] = rgb[2::3] = gris
        else:
            for i, indice in enumerate(fila):
                rgb[i * 3: i * 3 + 3] = bytes(paleta[indice])
        salida += rgb
    return ancho, alto, salida


def a_imagen(ancho, alto, datos):
    """La `imagen` que espera el adaptador: `{"ancho", "alto", "pixeles"}`, con los píxeles como alto × ancho × 3, de 0 a 1."""
    import numpy  # el Python de ComfyUI lo trae; el adaptador trabaja con él
    pixeles = numpy.frombuffer(bytes(datos), dtype=numpy.uint8).reshape(alto, ancho, 3).astype(numpy.float32) / numpy.float32(255.0)
    return {"ancho": ancho, "alto": alto, "pixeles": pixeles}


# --- el resumen -------------------------------------------------------------------------------------------------------------

def resumen(vigilante, entorno=(), caras=None, raices=(), variable=None, notas=(), imagen=None, carpeta=None):
    """Las líneas del resumen en pantalla."""
    lineas = ["comprobar_red.py · resumen", f"Python: {sys.version.split()[0]}"]
    if imagen:
        lineas.append(f"Imagen: {imagen}")
    if carpeta:
        lineas.append(f"Carpeta del modelo: {acortar_ruta(carpeta, raices)}")
    lineas.append(f"Variable {VARIABLE} antes de empezar: {'sin definir' if variable is None else variable}")
    lineas += [acortar_texto(n, raices) for n in notas]
    lineas += [acortar_texto(e, raices) for e in entorno]
    lineas.append("Caras detectadas: " + ("no se llegó a detectar" if caras is None else str(caras)))
    lineas.append(f"Intentos de conexión: {len(vigilante.intentos)}")
    for intento in vigilante.intentos:
        o = intento["origen"]
        lineas.append(f"  {intento['numero']}. {intento['funcion']} → {intento['destino']}")
        lineas.append(f"     origen: {o['nombre']} ({acortar_ruta(o['ruta'], raices)}:{o['linea']} en {o['funcion']})")
        lineas.append("     últimas llamadas (de la más antigua a la más reciente):")
        for ruta, linea, funcion in intento["ultimas"]:
            lineas.append(f"       - {acortar_ruta(ruta, raices)}:{linea} en {funcion}")
    de_pupila = sum(1 for i in vigilante.intentos if i["origen"]["nombre"] == "Pupila")
    lineas.append(f"Con origen en Pupila: {de_pupila} · de otros: {len(vigilante.intentos) - de_pupila}")
    return lineas


# --- la pasada --------------------------------------------------------------------------------------------------------------

def crear_parser():
    parser = argparse.ArgumentParser(prog="comprobar_red.py", add_help=False, allow_abbrev=False,
                                     description="Vigila la red mientras Pupila carga el modelo y detecta una imagen.")

    def error(mensaje):
        raise _UsoIncorrecto(mensaje)
    parser.error = error
    parser.add_argument("--comfyui", metavar="<carpeta de ComfyUI>",
                        help="la carpeta de ComfyUI, la que tiene dentro `models` (de ahí sale la del modelo)")
    parser.add_argument("--imagen", metavar="<imagen.png>", help="la imagen que se detecta: un PNG de 8 bits")
    parser.add_argument("--original", metavar="<carpeta de otro nodo>",
                        help="opcional: la carpeta de otro nodo que use insightface; se carga antes, también vigilado")
    return parser


class _UsoIncorrecto(Exception):
    pass


class _Entrada(str):
    """La carpeta de ComfyUI tal como la pone este script en el `sys.path`: un texto igual a cualquier otro, pero un objeto que se
    reconoce por identidad, para quitar luego esa entrada y no otra igual que ponga el original."""


def _cargar_el_original(carpeta, comfyui):
    """Importa el `__init__.py` del otro nodo como lo haría ComfyUI al arrancar, con el vigilante puesto."""
    # El original suele importar `folder_paths`, que vive en la carpeta de ComfyUI. Solo se añade si no estaba, y solo eso se quita.
    anadida = _Entrada(comfyui) if comfyui not in sys.path else None
    if anadida is not None:
        sys.path.insert(0, anadida)
    try:
        especificacion = importlib.util.spec_from_file_location("nodo_original_vigilado", os.path.join(carpeta, "__init__.py"),
                                                                submodule_search_locations=[carpeta])
        modulo = importlib.util.module_from_spec(especificacion)
        sys.modules["nodo_original_vigilado"] = modulo
        especificacion.loader.exec_module(modulo)
    finally:
        if anadida is not None:
            for i, entrada in enumerate(sys.path):
                if entrada is anadida:          # por identidad: si el original rehizo el camino con copias, no se toca ninguna
                    del sys.path[i]
                    break


def _la_pasada(args, salida, notas, raices):
    """Lo que se hace con el vigilante puesto. Devuelve `(código, entorno, caras)`; el código es 0 o 2."""
    src = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")
    if src not in sys.path:
        sys.path.insert(0, src)
    comfyui = os.path.abspath(args.comfyui)
    if args.original:
        try:
            _cargar_el_original(os.path.abspath(args.original), comfyui)
        except Exception as error:  # noqa: BLE001 — el otro nodo es código ajeno: lo que le pase se cuenta en el resumen, sin parar la pasada
            notas.append(f"El otro nodo no cargó: {type(error).__name__}: {error}")
    try:
        adaptador = importlib.import_module("pupila.adaptador")
    except ImportError as error:
        salida(f"No se pudo importar el adaptador de Pupila: {error}")
        return 2, [], None
    carpeta = os.path.join(comfyui, *CARPETA_DEL_MODELO)
    try:
        detector, entorno = adaptador.preparar_detector(carpeta)
    except adaptador.ErrorDelModelo as error:
        salida(acortar_texto(str(error), raices))
        return 2, [], None
    try:
        ancho, alto, datos = leer_png(args.imagen)
        imagen = a_imagen(ancho, alto, datos)
    except ValueError as error:
        salida(acortar_texto(str(error), raices))
        return 2, entorno, None
    except ImportError:
        salida("Hace falta numpy: usa el Python con el que arranca tu ComfyUI.")
        return 2, entorno, None
    try:
        resultado = detector(imagen, "normal", SUELO)
    except Exception as error:  # noqa: BLE001 — cualquier fallo del modelo se dice con su tipo y su mensaje; el resumen sale igualmente
        salida(acortar_texto(f"La detección falló: {type(error).__name__}: {error}", raices))
        return 2, entorno, None
    return 0, entorno, len(resultado["caras"])


def preparar_la_salida(flujo):
    """Redirigida a un fichero, la salida va en cp1252 en Windows, que no tiene «→»: mejor un «?» que perder el resumen."""
    flujo.reconfigure(errors="replace")


def main(argv=None, salida=print):
    argv = sys.argv[1:] if argv is None else list(argv)
    parser = crear_parser()
    if "-h" in argv or "--help" in argv:
        salida(parser.format_help())
        return 0
    try:
        args, sobran = parser.parse_known_args(argv)
    except _UsoIncorrecto:
        args, sobran = None, ["?"]
    if args is None or sobran or not args.comfyui or not args.imagen:
        salida("Faltan argumentos o sobra alguno: hay que dar --comfyui y --imagen.")
        salida(parser.format_usage())
        return 2
    variable = os.environ.get(VARIABLE)
    raices = [(os.path.abspath(args.comfyui), "<ComfyUI>"), (os.path.dirname(os.path.abspath(__file__)), "<Pupila>"),
              (sys.prefix, "<python>"), (sys.base_prefix, "<python>"), (os.path.expanduser("~"), "<inicio>")]
    notas, vigilante = [], Vigilante()
    vigilante.instalar()
    try:
        codigo, entorno, caras = _la_pasada(args, salida, notas, raices)
    finally:
        vigilante.quitar()
    carpeta = os.path.join(os.path.abspath(args.comfyui), *CARPETA_DEL_MODELO)
    for linea in resumen(vigilante, entorno, caras, raices, variable, notas, os.path.basename(args.imagen), carpeta):
        salida(linea)
    return 1 if codigo == 0 and vigilante.intentos else codigo


if __name__ == "__main__":
    preparar_la_salida(sys.stdout)
    sys.exit(main())
