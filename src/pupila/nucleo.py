# SPDX-License-Identifier: GPL-3.0-or-later
"""El núcleo de Pupila: geometría y máscaras de los ojos, en Python base.

Solo biblioteca estándar. No importa nada del paquete. Ningún dato se modifica: cada función devuelve datos
nuevos. Los números de los recuadros son (x1, y1, x2, y2); x crece a la derecha e y hacia abajo; el píxel
(i, j) cubre de i a i+1 y de j a j+1 y su centro es (i + 0,5, j + 0,5).
"""
import copy
import json
import math
from decimal import ROUND_HALF_UP, Decimal

# --- Constantes -----------------------------------------------------------------------------------
ANCHO_DEL_OVALO = 0.30  # ancho del ojo aproximado, por la distancia entre ojos
ALTO_DEL_OVALO = 0.45  # alto del ojo aproximado, por su ancho
VERTICES_DEL_OVALO = 16  # vértices del ojo aproximado
TOPE_DEL_BORDE = 99  # px: el borde del suavizado nunca pasa de aquí


class ErrorDelDetector(ValueError):
    """El detector devolvió datos inválidos. El mensaje dice cuál y por qué."""


class ErrorDeEntrada(ValueError):
    """Un mando fuera de rango o una entrada mal hecha."""


def _es_finito(valor):
    """Un número finito. Un `bool` no es un número aunque en Python sea un `int`."""
    return isinstance(valor, (int, float)) and not isinstance(valor, bool) and math.isfinite(valor)


# --- el redondeo y el área ------------------------------------------------------------------------

def redondear_entero(valor):
    """El entero más cercano, con la mitad hacia arriba. No es el `round` de Python (la mitad al par)."""
    if not _es_finito(valor):
        raise ValueError(f"no se puede redondear un valor no finito: {valor!r}")
    return math.floor(valor + 0.5)


def area_redondeada(recuadro):
    """Ancho redondeado × alto redondeado (no las coordenadas); un lado negativo cuenta como 0."""
    x1, y1, x2, y2 = recuadro
    ancho = max(0, redondear_entero(x2 - x1))
    alto = max(0, redondear_entero(y2 - y1))
    return ancho * alto


# --- el solape -------------------------------------------------------------------------------------

def _area_de_enteros(recuadro):
    x1, y1, x2, y2 = recuadro
    if x2 - x1 <= 0 or y2 - y1 <= 0:
        raise ValueError("recuadro de área 0")
    return (x2 - x1) * (y2 - y1)


def iou(a, b):
    """Intersección ÷ unión de dos recuadros, con las cuatro coordenadas redondeadas."""
    a = tuple(redondear_entero(v) for v in a)
    b = tuple(redondear_entero(v) for v in b)
    area_a = _area_de_enteros(a)
    area_b = _area_de_enteros(b)
    ancho = max(0, min(a[2], b[2]) - max(a[0], b[0]))
    alto = max(0, min(a[3], b[3]) - max(a[1], b[1]))
    interseccion = ancho * alto
    return interseccion / (area_a + area_b - interseccion)


# --- los recuadros --------------------------------------------------------------------------------

def caja_de_puntos(puntos):
    """El recuadro de enteros que contiene los puntos: el mínimo hacia abajo y el máximo hacia arriba."""
    if len(puntos) == 0:
        raise ValueError("no hay puntos para hacer un recuadro")
    for x, y in puntos:
        if not (_es_finito(x) and _es_finito(y)):
            raise ValueError(f"punto no finito: {(x, y)!r}")
    return (
        math.floor(min(x for x, _ in puntos)),
        math.floor(min(y for _, y in puntos)),
        math.ceil(max(x for x, _ in puntos)),
        math.ceil(max(y for _, y in puntos)),
    )


def centro_del_recuadro(recuadro):
    """El punto medio de un recuadro."""
    x1, y1, x2, y2 = recuadro
    return ((x1 + x2) / 2, (y1 + y2) / 2)


def recuadro_con_margen(recuadro, margen, ancho_imagen, alto_imagen):
    """El recuadro de un ojo crecido lo mismo que su máscara (`margen` × su lado mayor) y recortado a la imagen."""
    x1, y1, x2, y2 = recuadro
    radio = redondear_entero(margen * max(x2 - x1, y2 - y1))
    return (
        max(0, x1 - radio),
        max(0, y1 - radio),
        min(ancho_imagen, x2 + radio),
        min(alto_imagen, y2 + radio),
    )


# --- el casco y el contorno -----------------------------------------------------------------------

def _giro(o, a, b):
    """Positivo si o → a → b gira a la izquierda; 0 si están alineados."""
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def casco_convexo(puntos):
    """Los vértices del casco convexo en sentido antihorario, sin repetir el primero ni dejar puntos alineados."""
    unicos = sorted({(float(x), float(y)) for x, y in puntos})
    if len(unicos) < 3:
        return unicos
    cadenas = []
    for recorrido in (unicos, unicos[::-1]):
        cadena = []
        for punto in recorrido:
            while len(cadena) >= 2 and _giro(cadena[-2], cadena[-1], punto) <= 0:
                cadena.pop()
            cadena.append(punto)
        cadenas.append(cadena)
    return cadenas[0][:-1] + cadenas[1][:-1]


def contorno_valido(puntos):
    """Falso si los puntos distintos son menos de 3 o están todos alineados."""
    for x, y in puntos:
        if not (_es_finito(x) and _es_finito(y)):
            raise ValueError(f"punto no finito: {(x, y)!r}")
    distintos = {(x, y) for x, y in puntos}
    if len(distintos) < 3:
        return False
    return len(casco_convexo(list(distintos))) >= 3


# --- el ojo que solo trae su centro ---------------------------------------------------------------

def ojo_aproximado(centro, distancia_entre_ojos):
    """Un óvalo horizontal de 16 vértices centrado en `centro`, para el ojo que no trae contorno."""
    if not (_es_finito(distancia_entre_ojos) and distancia_entre_ojos > 0):
        raise ValueError(f"la distancia entre ojos tiene que ser mayor que 0: {distancia_entre_ojos!r}")
    ancho = ANCHO_DEL_OVALO * distancia_entre_ojos
    alto = ALTO_DEL_OVALO * ancho
    a, b = ancho / 2, alto / 2
    cx, cy = centro
    vertices = []
    for k in range(VERTICES_DEL_OVALO):
        t = 2 * math.pi * k / VERTICES_DEL_OVALO
        vertices.append((cx + a * math.cos(t), cy + b * math.sin(t)))
    return vertices


# --- el relleno -------------------------------------------------------------------------------------

def rellenar_poligono(vertices, x0, y0, ancho, alto):
    """`alto` filas de `ancho` valores, 1,0 donde el centro del píxel cae dentro del polígono convexo y 0,0 fuera.

    El píxel (i, j) de la ventana tiene su centro en (x0 + i + 0,5, y0 + j + 0,5). En horizontal, dentro es el
    tramo [xa, xb) que corta la recta del centro; en vertical, las filas de [ymin, ymax): la misma regla en los
    dos ejes, el borde de arriba y el de la izquierda cuentan y el de abajo y el de la derecha no.
    """
    filas = [[0.0] * ancho for _ in range(alto)]
    n = len(vertices)
    if n < 3:
        return filas
    y_arriba = min(y for _, y in vertices)
    y_abajo = max(y for _, y in vertices)
    for j in range(alto):
        y = y0 + j + 0.5
        if not y_arriba <= y < y_abajo:
            continue
        cortes = []
        for k in range(n):
            px, py = vertices[k]
            qx, qy = vertices[(k + 1) % n]
            if py == qy:
                if py == y:
                    cortes += [px, qx]
            elif min(py, qy) <= y <= max(py, qy):
                cortes.append(px + (y - py) * (qx - px) / (qy - py))
        if not cortes:
            continue
        primero = max(0, math.ceil(min(cortes) - x0 - 0.5))
        fin = min(ancho, math.ceil(max(cortes) - x0 - 0.5))
        for i in range(primero, fin):
            filas[j][i] = 1.0
    return filas


# --- el ensanchado ----------------------------------------------------------------------------------

def _tramos_de_unos(fila):
    """Los tramos [a, b] (índices, ambos incluidos) de valores mayores que 0 seguidos."""
    tramos = []
    a = None
    for i, valor in enumerate(fila):
        if valor > 0:
            if a is None:
                a = i
        elif a is not None:
            tramos.append((a, i - 1))
            a = None
    if a is not None:
        tramos.append((a, len(fila) - 1))
    return tramos


def ensanchar(filas, radio):
    """Las mismas filas con cada tramo de unos crecido un disco de `radio` píxeles; el tamaño no cambia."""
    if radio < 0:
        raise ValueError(f"el radio no puede ser negativo: {radio!r}")
    if radio == 0:
        return [list(fila) for fila in filas]
    alto = len(filas)
    ancho = len(filas[0]) if alto else 0
    nuevas = [[0.0] * ancho for _ in range(alto)]
    for j, fila in enumerate(filas):
        for a, b in _tramos_de_unos(fila):
            for dy in range(-radio, radio + 1):
                destino = j + dy
                if 0 <= destino < alto:
                    semiancho = math.isqrt(radio * radio - dy * dy)
                    primero = max(0, a - semiancho)
                    ultimo = min(ancho - 1, b + semiancho)
                    nuevas[destino][primero:ultimo + 1] = [1.0] * (ultimo - primero + 1)
    return nuevas


# --- el suavizado -----------------------------------------------------------------------------------

def _media_movil(valores, mitad, ancho_efectivo, repetir_inicio=False, repetir_fin=False):
    """Cada valor pasa a ser la media de los `ancho_efectivo` valores centrados en él.

    Fuera de la lista vale 0, salvo en el lado que se pide repetir: ahí vale lo que vale el valor de ese extremo.
    """
    n = len(valores)
    if n == 0:
        return []
    antes = [valores[0] if repetir_inicio else 0.0] * mitad
    despues = [valores[-1] if repetir_fin else 0.0] * mitad
    acumuladas = [0.0] * (n + 2 * mitad + 1)
    for i, valor in enumerate(antes + list(valores) + despues):
        acumuladas[i + 1] = acumuladas[i] + valor
    return [(acumuladas[i + 2 * mitad + 1] - acumuladas[i]) / ancho_efectivo for i in range(n)]


def suavizar(filas, borde, repetir_borde=(False, False, False, False)):
    """Las filas con el borde difuminado: media móvil horizontal y luego vertical, de `borde` px (impar o el siguiente).

    `repetir_borde` = (izquierda, arriba, derecha, abajo): los lados donde la imagen recortó la ventana. Ahí lo que
    queda fuera vale lo mismo que el borde; en los demás lados, 0.
    """
    if borde < 0:
        raise ValueError(f"el borde no puede ser negativo: {borde!r}")
    if borde == 0:
        return [list(fila) for fila in filas]
    izquierda, arriba, derecha, abajo = repetir_borde
    ancho_efectivo = borde if borde % 2 == 1 else borde + 1
    mitad = ancho_efectivo // 2
    horizontal = [_media_movil(fila, mitad, ancho_efectivo, izquierda, derecha) for fila in filas]
    columnas = [_media_movil(list(columna), mitad, ancho_efectivo, arriba, abajo) for columna in zip(*horizontal)]
    return [[min(1.0, max(0.0, valor)) for valor in fila] for fila in zip(*columnas)] if columnas else horizontal


# --- unir ventanas ----------------------------------------------------------------------------------

def unir_ventanas(ventanas):
    """La ventana mínima que contiene todas, con el máximo punto a punto donde se pisan; `None` si no hay ninguna."""
    presentes = [v for v in ventanas if v is not None]
    if not presentes:
        return None
    x0 = min(v["x"] for v in presentes)
    y0 = min(v["y"] for v in presentes)
    x1 = max(v["x"] + v["ancho"] for v in presentes)
    y1 = max(v["y"] + v["alto"] for v in presentes)
    filas = [[0.0] * (x1 - x0) for _ in range(y1 - y0)]
    for v in presentes:
        desplazamiento = v["x"] - x0
        for j, fila in enumerate(v["filas"]):
            destino = filas[v["y"] - y0 + j]
            for i, valor in enumerate(fila):
                if valor > destino[desplazamiento + i]:  # noqa: PLR1730 — se ejecuta en cada píxel: `max` añadiría una llamada
                    destino[desplazamiento + i] = valor
    return {"x": x0, "y": y0, "ancho": x1 - x0, "alto": y1 - y0, "filas": filas}


# --- la ventana de un ojo ---------------------------------------------------------------------------

def dibujar_ventana(vertices, ancho_imagen, alto_imagen, margen, suavizado):
    """La máscara de un ojo, solo en su zona: casco, relleno, margen (ensanchado) y suavizado; `None` si cae fuera."""
    casco = casco_convexo(vertices)
    x1, y1, x2, y2 = caja_de_puntos(casco)
    ancho_del_ojo = max(x2 - x1, y2 - y1)
    radio = redondear_entero(margen * ancho_del_ojo)
    borde = min(TOPE_DEL_BORDE, redondear_entero(suavizado * ancho_del_ojo))
    holgura = radio + borde // 2
    # La ventana que se quería, sin recortar; los lados donde la imagen la recorta son los que `suavizar` repite.
    recortes = (x1 - holgura < 0, y1 - holgura < 0, x2 + holgura > ancho_imagen, y2 + holgura > alto_imagen)
    x = max(0, x1 - holgura)
    y = max(0, y1 - holgura)
    ancho = min(ancho_imagen, x2 + holgura) - x
    alto = min(alto_imagen, y2 + holgura) - y
    if ancho <= 0 or alto <= 0:
        return None
    filas = rellenar_poligono(casco, x, y, ancho, alto)
    filas = ensanchar(filas, radio)
    filas = suavizar(filas, borde, recortes)
    return {"x": x, "y": y, "ancho": ancho, "alto": alto, "filas": filas}


# --- los mandos -------------------------------------------------------------------------------------

_MANDOS = ("margen", "suavizado", "umbral", "ojo_minimo", "ojos_dudosos", "busqueda")


def _texto_del_valor(valor):
    """El valor para un mensaje: decimales con coma."""
    return repr(valor).replace(".", ",") if isinstance(valor, float) else repr(valor)


def validar_ajustes(ajustes):
    """Una copia de los mandos con los tipos fijados, o un `ErrorDeEntrada` con todos los fallos, uno por línea."""
    if not isinstance(ajustes, dict):
        raise ErrorDeEntrada(f"los ajustes tienen que ser un diccionario: {_texto_del_valor(ajustes)}")
    fallos = []
    faltan = [clave for clave in _MANDOS if clave not in ajustes]
    sobran = [clave for clave in ajustes if clave not in _MANDOS]
    if faltan:
        fallos.append("faltan mandos: " + ", ".join(faltan))
    if sobran:
        fallos.append("sobran mandos: " + ", ".join(str(clave) for clave in sobran))
    copia = {}
    for nombre in _MANDOS:
        if nombre not in ajustes:
            continue
        valor = ajustes[nombre]
        if nombre in ("margen", "suavizado", "umbral"):
            if not _es_finito(valor):
                fallos.append(f"{nombre} tiene que ser un número finito: {_texto_del_valor(valor)}")
            elif not 0 <= valor <= 1:
                fallos.append(f"{nombre} fuera de 0–1: {_texto_del_valor(valor)}")
            else:
                copia[nombre] = float(valor)
        elif nombre == "ojo_minimo":
            if not _es_finito(valor):
                fallos.append(f"ojo_minimo tiene que ser un número finito: {_texto_del_valor(valor)}")
            elif valor < 0:
                fallos.append(f"ojo_minimo fuera de 0 o más: {_texto_del_valor(valor)}")
            else:
                copia[nombre] = float(valor)
        elif not isinstance(valor, bool):
            fallos.append(f"{nombre} tiene que ser sí o no (un booleano): {_texto_del_valor(valor)}")
        else:
            copia[nombre] = valor
    if fallos:
        raise ErrorDeEntrada("\n".join(fallos))
    return {clave: copia[clave] for clave in _MANDOS}


# --- la cara que da el detector ---------------------------------------------------------------------

def _es_punto(punto):
    return isinstance(punto, (tuple, list)) and len(punto) == 2 and all(_es_finito(v) for v in punto)


def validar_cara_cruda(cara, posicion, pasada="normal"):
    """La misma cara, sin copiarla, o `ErrorDelDetector` diciendo cuál (por orden de llegada, en qué pasada) y por qué."""
    def invalida(motivo):
        raise ErrorDelDetector(f"el detector devolvió datos inválidos: cara {posicion} de la búsqueda {pasada} "
                               f"(por orden de llegada): {motivo}")

    if not isinstance(cara, dict):
        invalida("la cara no es un diccionario")
    for clave, nombre in (("recuadro", "el recuadro"), ("puntuacion", "la puntuación"), ("ojos", "los ojos")):
        if clave not in cara:
            invalida(f"falta {nombre}")
    recuadro = cara["recuadro"]
    if not (isinstance(recuadro, (tuple, list)) and len(recuadro) == 4 and all(_es_finito(v) for v in recuadro)):
        invalida(f"recuadro que no son cuatro números finitos: {recuadro!r}")
    x1, y1, x2, y2 = recuadro
    if not (x2 > x1 and y2 > y1):
        invalida(f"recuadro invertido o sin tamaño: {tuple(recuadro)!r}")
    if area_redondeada(recuadro) <= 0:
        invalida(f"recuadro de área 0 (el ancho o el alto redondeado es 0): {tuple(recuadro)!r}")
    if redondear_entero(x2) - redondear_entero(x1) < 1 or redondear_entero(y2) - redondear_entero(y1) < 1:
        invalida(f"recuadro de área 0 al redondear las cuatro coordenadas: {tuple(recuadro)!r}")
    puntuacion = cara["puntuacion"]
    if not _es_finito(puntuacion):
        invalida(f"puntuación que no es un número finito: {puntuacion!r}")
    if not 0 <= puntuacion <= 1:
        invalida(f"puntuación fuera de 0–1: {_texto_del_valor(puntuacion)}")
    ojos = cara["ojos"]
    if not (isinstance(ojos, (list, tuple)) and len(ojos) == 2):
        invalida("ojos: tiene que haber exactamente dos")
    for numero, ojo in enumerate(ojos, start=1):
        if not isinstance(ojo, dict):
            invalida(f"ojo {numero}: no es un diccionario")
        contorno, centro = ojo.get("contorno"), ojo.get("centro")
        if contorno is None and centro is None:
            invalida(f"ojo {numero}: no trae contorno ni centro")
        if contorno is not None and not (isinstance(contorno, (list, tuple)) and len(contorno) >= 6 and all(_es_punto(p) for p in contorno)):
            invalida(f"ojo {numero}: contorno que no son 6 puntos o más con dos números finitos cada uno")
        if centro is not None and not _es_punto(centro):
            invalida(f"ojo {numero}: centro que no son dos números finitos: {centro!r}")
    return cara


def validar_resultado_del_detector(resultado, pasada="normal"):
    """El mismo resultado, sin copiarlo, o `ErrorDelDetector`: es un diccionario con `caras` (lista) y `ve_candidatas` (bool)."""
    def invalido(motivo):
        raise ErrorDelDetector(f"el detector devolvió datos inválidos: en la búsqueda {pasada} {motivo}")

    if not isinstance(resultado, dict):
        invalido("el resultado no es un diccionario")
    for clave in ("caras", "ve_candidatas"):
        if clave not in resultado:
            invalido(f"falta `{clave}`")
    if not isinstance(resultado["caras"], list):
        invalido("`caras` no es una lista")
    if not isinstance(resultado["ve_candidatas"], bool):
        invalido(f"`ve_candidatas` no es sí o no (bool): {resultado['ve_candidatas']!r}")
    return resultado


# --- el umbral y la numeración -------------------------------------------------------------------------

def filtrar_por_umbral(caras, umbral, suelo):
    """(aceptadas, descartadas): las de puntuación de `umbral` en adelante, y las de `suelo` en adelante pero menor que `umbral`."""
    aceptadas, descartadas = [], []
    for cara in caras:
        puntuacion = cara["puntuacion"]
        if puntuacion >= umbral:
            aceptadas.append(copy.deepcopy(cara))
        elif puntuacion >= suelo:
            descartadas.append({"recuadro": copy.deepcopy(cara["recuadro"]), "puntuacion": puntuacion})
    return aceptadas, descartadas


def numerar_caras(caras):
    """Una lista nueva de caras nuevas con `numero` de 1 a n: más área, más puntuación, menor x1, menor y1, llegada."""
    ordenadas = sorted(caras, key=lambda c: (-area_redondeada(c["recuadro"]), -c["puntuacion"], c["recuadro"][0], c["recuadro"][1]))
    resultado = []
    for numero, cara in enumerate(ordenadas, start=1):
        nueva = copy.deepcopy(cara)
        nueva["numero"] = numero
        nueva["notas"] = []
        nueva["ventana"] = None
        resultado.append(nueva)
    return resultado


# --- los ojos medidos ------------------------------------------------------------------------------------

def _ojo_medido(contorno, valido, aproximado):
    recuadro = caja_de_puntos(contorno)
    return {"contorno": contorno, "recuadro": recuadro, "centro": centro_del_recuadro(recuadro),
            "ancho": max(recuadro[2] - recuadro[0], recuadro[3] - recuadro[1]), "aproximado": aproximado,
            "valido": valido, "usable": None, "motivo": None, "detalle": None, "dudoso": False, "nombre": None}


def preparar_ojos(cara):
    """Los dos `ojo` de la cara, medidos y sin estado todavía (`usable` es `None`)."""
    crudos = cara["ojos"]
    ojos = []
    for crudo in crudos:
        contorno = crudo.get("contorno")
        if contorno is not None:
            contorno = [tuple(p) for p in contorno]
            ojo = _ojo_medido(contorno, contorno_valido(contorno), False)
            if crudo.get("centro") is not None:
                ojo["centro"] = tuple(crudo["centro"])  # manda el centro del detector; el contorno solo da el recuadro
            ojos.append(ojo)
        else:
            ojos.append(None)
    centros = [ojo["centro"] if ojo is not None else crudo.get("centro") for ojo, crudo in zip(ojos, crudos)]
    distancia = None
    if all(c is not None for c in centros):
        distancia = math.hypot(centros[0][0] - centros[1][0], centros[0][1] - centros[1][1])
    for k, ojo in enumerate(ojos):
        if ojo is not None:
            continue
        centro = tuple(crudos[k]["centro"])
        try:
            contorno = ojo_aproximado(centro, distancia)
        except (TypeError, ValueError):
            ojos[k] = {"contorno": None, "recuadro": None, "centro": centro, "ancho": 0, "aproximado": False,
                       "valido": False, "usable": None, "motivo": None, "detalle": None, "dudoso": False, "nombre": None}
        else:
            ojos[k] = _ojo_medido(contorno, True, True)
            ojos[k]["centro"] = centro  # manda el centro que dio el detector; el del recuadro solo si no hay otro
    if distancia is not None and distancia < 0.01:
        for ojo in ojos:
            ojo["valido"] = False
    return ojos


# --- el estado de un ojo --------------------------------------------------------------------------------------

def estado_del_ojo(ojo, otro, cara, ajustes):
    """Una copia del ojo con `usable`, `motivo` y `detalle`: el del primer control que no pasa."""
    nuevo = copy.deepcopy(ojo)

    def no_usable(motivo, detalle=None):
        nuevo.update(usable=False, motivo=motivo, detalle=detalle)
        return nuevo

    if not ojo["valido"]:
        return no_usable("contorno inválido")
    if ojo["ancho"] < ajustes["ojo_minimo"]:
        return no_usable("demasiado pequeño", {"ancho_px": ojo["ancho"], "minimo_px": float(ajustes["ojo_minimo"])})
    if otro["valido"] and ojo["ancho"] < 0.5 * otro["ancho"]:
        return no_usable("contorno aplastado", {"ancho_px": ojo["ancho"], "ancho_del_otro_px": otro["ancho"]})
    centro = ojo["centro"]
    x1, y1, x2, y2 = cara["recuadro"]
    if centro is not None and not (x1 <= centro[0] <= x2 and y1 <= centro[1] <= y2):
        return no_usable("fuera de su cara")
    nuevo.update(usable=True, motivo=None, detalle=None)
    return nuevo


# --- perfil, solape y duda ---------------------------------------------------------------------------------------

def marcar_perfil(cara):
    """Las notas de la cara: «de perfil o girada» si los ojos están muy juntos para su tamaño."""
    if not (cara["ojos"][0]["valido"] and cara["ojos"][1]["valido"]):
        return []  # un ojo inválido no hace de perfil a la cara
    a, b = cara["ojos"][0]["centro"], cara["ojos"][1]["centro"]
    if a is None or b is None:
        return []
    x1, _, x2, _ = cara["recuadro"]
    if math.hypot(a[0] - b[0], a[1] - b[1]) < 0.25 * (x2 - x1):
        return ["de perfil o girada"]
    return []


def resolver_solapes(caras):
    """Las caras (copias) con los ojos que solapan con el de una cara de mayor puntuación marcados como no usables."""
    copias = copy.deepcopy(caras)
    orden = sorted(range(len(copias)), key=lambda i: (-copias[i]["puntuacion"], copias[i]["numero"]))
    aceptados = []  # (posición de la cara, número de la cara, recuadro)
    for i in orden:
        cara = copias[i]
        for ojo in cara["ojos"]:
            if not ojo["usable"]:
                continue
            tapado = None  # (iou, número de la cara): el de mayor IoU; si empatan, el primero aceptado
            for j, numero, recuadro in aceptados:
                if j == i:
                    continue
                valor = iou(ojo["recuadro"], recuadro)
                if valor > 0.5 and (tapado is None or valor > tapado[0]):
                    tapado = (valor, numero)
            if tapado is None:
                aceptados.append((i, cara["numero"], ojo["recuadro"]))
            else:
                ojo.update(usable=False, motivo=f"solapa con el ojo de la cara {tapado[1]}",
                           detalle={"iou": tapado[0], "cara_solapada": tapado[1]})
    return copias


def marcar_dudosos(caras, ajustes):
    """Las caras (copias) con los ojos dudosos marcados: usables con la nota, o no usables, según `ojos_dudosos`."""
    copias = copy.deepcopy(caras)
    banda = 1.25 * ajustes["ojo_minimo"]
    for cara in copias:
        for ojo, otro in zip(cara["ojos"], reversed(cara["ojos"])):
            if not ojo["usable"]:
                continue
            ancho_del_otro = otro["ancho"] if otro["valido"] else None
            dudoso = ojo["ancho"] < banda or (ancho_del_otro is not None and ojo["ancho"] < 0.65 * ancho_del_otro)
            if not dudoso:
                continue
            if ajustes["ojos_dudosos"]:
                ojo["dudoso"] = True
            else:
                ojo.update(usable=False, motivo="dudoso",
                           detalle={"ancho_px": ojo["ancho"], "limite_de_duda_px": banda, "ancho_del_otro_px": ancho_del_otro})
    return copias


# --- los nombres --------------------------------------------------------------------------------------------------

def nombrar_ojos(cara):
    """La cara (copia) con `nombre` en cada ojo: izquierda/derecha, o arriba/abajo si están más separados en vertical."""
    nueva = copy.deepcopy(cara)
    a, b = nueva["ojos"]
    if not (a["valido"] or b["valido"]) or a["centro"] is None or b["centro"] is None or a["centro"] == b["centro"]:
        # Sin nombres (los dos inválidos, sin centro o con el mismo centro): por la x del centro y, si empatan, por la y.
        nueva["ojos"] = sorted(nueva["ojos"], key=lambda o: (o["centro"] is None, o["centro"] or (0, 0)))
        return nueva
    dx = abs(a["centro"][0] - b["centro"][0])
    dy = abs(a["centro"][1] - b["centro"][1])
    eje, menor, mayor = (1, "arriba de la imagen", "abajo de la imagen") if dy > dx else (0, "izquierda de la imagen", "derecha de la imagen")
    primero_es_menor = a["centro"][eje] < b["centro"][eje]
    a["nombre"], b["nombre"] = (menor, mayor) if primero_es_menor else (mayor, menor)
    nueva["ojos"] = [a, b] if primero_es_menor else [b, a]  # menor primero: izquierda antes que derecha, arriba antes que abajo
    return nueva


# --- juntar las dos pasadas ----------------------------------------------------------------------------------------

def unir_pasadas(pasada_normal, pasada_ampliada):
    """(caras unidas, extras): las de la segunda pasada que no son una de la primera (IoU mayor de 0,5) van al final."""
    unidas = copy.deepcopy(list(pasada_normal))
    primeras = [cara["recuadro"] for cara in pasada_normal]
    extras = 0
    for cara in pasada_ampliada:
        mejor, mejor_iou = None, 0.5  # hay que pasar de 0,5; con IoU iguales, la primera
        for k, recuadro in enumerate(primeras):
            valor = iou(cara["recuadro"], recuadro)
            if valor > mejor_iou:
                mejor, mejor_iou = k, valor
        if mejor is None:
            unidas.append(copy.deepcopy(cara))
            extras += 1
        elif cara["puntuacion"] > unidas[mejor]["puntuacion"]:
            unidas[mejor] = copy.deepcopy(cara)
    return unidas, extras


# --- la máscara de una cara -----------------------------------------------------------------------------------------

def ventana_de_la_cara(cara, ajustes, ancho_imagen, alto_imagen):
    """La unión de las ventanas de sus ojos usables, o `None` si no hay ninguno (o caen fuera de la imagen)."""
    ventanas = [dibujar_ventana(ojo["contorno"], ancho_imagen, alto_imagen, ajustes["margen"], ajustes["suavizado"])
                for ojo in cara["ojos"] if ojo["usable"]]
    return unir_ventanas(ventanas)


# --- una imagen ---------------------------------------------------------------------------------------------------------

def procesar_imagen(imagen, numero_de_imagen, detector, ajustes):
    """Todo el trabajo de una imagen: detectar, validar, filtrar, numerar, juzgar los ojos y dibujar las máscaras."""
    suelo = min(0.30, ajustes["umbral"])
    normal = detector(imagen, "normal", suelo)
    ampliada = detector(imagen, "ampliada", suelo) if ajustes["busqueda"] else None
    pasadas = []
    dadas = [("normal", normal)] + ([("ampliada", ampliada)] if ajustes["busqueda"] else [])
    for nombre_de_pasada, resultado in dadas:
        validar_resultado_del_detector(resultado, nombre_de_pasada)
        for posicion, cara in enumerate(resultado["caras"], start=1):
            validar_cara_cruda(cara, posicion, nombre_de_pasada)
        pasadas.append(resultado["caras"])
    extras = 0
    if len(pasadas) == 2:
        crudas, extras = unir_pasadas(pasadas[0], pasadas[1])
    else:
        crudas = pasadas[0]
    ve_candidatas = all(resultado["ve_candidatas"] for _, resultado in dadas)  # sí solo si lo dicen todas las pasadas
    aceptadas, descartadas = filtrar_por_umbral(crudas, ajustes["umbral"], suelo)
    if not ve_candidatas:
        descartadas = []
    caras = numerar_caras(aceptadas)
    for cara in caras:
        a, b = preparar_ojos(cara)
        cara["ojos"] = [estado_del_ojo(a, b, cara, ajustes), estado_del_ojo(b, a, cara, ajustes)]
        cara["notas"] = marcar_perfil(cara)
    caras = resolver_solapes(caras)
    caras = marcar_dudosos(caras, ajustes)
    caras = [nombrar_ojos(cara) for cara in caras]
    ancho, alto = imagen["ancho"], imagen["alto"]
    for cara in caras:
        cara["ventana"] = ventana_de_la_cara(cara, ajustes, ancho, alto)
    return {"numero": numero_de_imagen, "ancho": ancho, "alto": alto, "caras": caras, "descartadas": descartadas,
            "ve_candidatas": ve_candidatas, "extras": extras, "ventana": unir_ventanas([c["ventana"] for c in caras])}


# --- el texto -------------------------------------------------------------------------------------------------------------

def formato_decimal(valor, decimales):
    """El número con coma decimal y `decimales` cifras; la mitad va hacia arriba, como en todo el núcleo."""
    if not _es_finito(valor):
        raise ValueError(f"no se puede dar formato a un valor no finito: {valor!r}")
    if not (isinstance(decimales, int) and not isinstance(decimales, bool) and decimales >= 0):
        raise ValueError(f"los decimales tienen que ser un entero de 0 o más: {decimales!r}")
    redondeado = Decimal(repr(valor)).quantize(Decimal(1).scaleb(-decimales), rounding=ROUND_HALF_UP)
    if redondeado == 0:
        redondeado = abs(redondeado)  # nada de «-0,00»
    return format(redondeado, "f").replace(".", ",")


def plural(n, singular, plural_):
    """«1 cara», «2 caras», «0 caras»."""
    if not (isinstance(n, int) and not isinstance(n, bool)):
        raise ValueError(f"el número tiene que ser un entero: {n!r}")  # noqa: TRY004 — `ValueError`, como las demás funciones de texto
    return f"{n} {singular if n == 1 else plural_}"


def serializar_datos(datos):
    """El texto JSON de los datos: tildes como tildes, sangría de 2, claves en su orden."""
    return json.dumps(datos, ensure_ascii=False, indent=2, allow_nan=False)


# --- los datos -------------------------------------------------------------------------------------------------------------

def _contar(resultados):
    n_caras = sum(len(r["caras"]) for r in resultados)
    n_ojos = sum(1 for r in resultados for c in r["caras"] for o in c["ojos"] if o["usable"])
    return n_caras, n_ojos


def _lista_de_enteros(recuadro):
    return [redondear_entero(v) for v in recuadro]


def construir_datos(resultados, ajustes, entorno, mascaras):
    """El diccionario de los datos, con solo tipos de JSON y sus claves siempre en el mismo orden."""
    indices = {(m["imagen"], m["cara"]): k for k, m in enumerate(mascaras)}
    imagenes = []
    for r in resultados:
        caras = []
        for cara in r["caras"]:
            ojos = []
            for ojo in cara["ojos"]:
                recuadro = None
                if ojo["valido"] and ojo["recuadro"] is not None:
                    recuadro = _lista_de_enteros(ojo["recuadro"])  # el del detector, sin margen
                ojos.append({"nombre": ojo["nombre"], "usable": ojo["usable"], "motivo": ojo["motivo"],
                             "detalle": copy.deepcopy(ojo["detalle"]), "aproximado": ojo["aproximado"],
                             "dudoso": ojo["dudoso"], "recuadro": recuadro})
            caras.append({"numero": cara["numero"], "recuadro": _lista_de_enteros(cara["recuadro"]),
                          "puntuacion": float(cara["puntuacion"]), "notas": list(cara["notas"]),
                          "mascara": indices.get((r["numero"], cara["numero"])), "ojos": ojos})
        imagenes.append({"numero": r["numero"], "ancho": r["ancho"], "alto": r["alto"], "ve_candidatas": r["ve_candidatas"],
                         "extras": r["extras"],
                         "descartadas": [{"recuadro": _lista_de_enteros(d["recuadro"]), "puntuacion": float(d["puntuacion"])}
                                         for d in r["descartadas"]],
                         "caras": caras})
    n_caras, n_ojos = _contar(resultados)
    return {"version": 1, "ajustes": {clave: ajustes[clave] for clave in _MANDOS}, "entorno": list(entorno),
            "imagenes": imagenes,
            "mascaras": [{"indice": k, "imagen": m["imagen"], "cara": m["cara"]} for k, m in enumerate(mascaras)],
            "n_caras": n_caras, "n_ojos": n_ojos}


# --- el informe --------------------------------------------------------------------------------------------------------------

def _cifra(valor):
    """Un número del detalle para el texto: entero si es entero; si no, con dos decimales y coma."""
    if isinstance(valor, float):
        return str(int(valor)) if valor.is_integer() else formato_decimal(valor, 2)
    return str(valor)


def _texto_del_recuadro(recuadro):
    x1, y1, x2, y2 = recuadro
    return f"recuadro x={x1} y={y1} ancho={x2 - x1} alto={y2 - y1}"


def _linea_del_ojo(ojo):
    nombre = ojo["nombre"] if ojo["nombre"] is not None else "sin nombre"
    if ojo["usable"]:
        partes = ["usable"] + (["dudoso"] if ojo["dudoso"] else []) + (["aproximado"] if ojo["aproximado"] else [])
        if ojo["recuadro"] is not None:
            partes.append(_texto_del_recuadro(ojo["recuadro"]))
        return f"  Ojo {nombre}: " + " · ".join(partes)
    motivo, d = ojo["motivo"], ojo["detalle"]
    texto = f"NO usable · {motivo}"
    if motivo == "contorno aplastado":
        texto += f" (ancho {_cifra(d['ancho_px'])} px frente a {_cifra(d['ancho_del_otro_px'])} px del otro ojo)"
    elif motivo == "demasiado pequeño":
        texto += f" ({_cifra(d['ancho_px'])} px, mínimo {_cifra(d['minimo_px'])})"
    elif motivo == "dudoso":
        texto += f" ({_cifra(d['ancho_px'])} px, límite de duda {_cifra(d['limite_de_duda_px'])} px"
        if d["ancho_del_otro_px"] is not None:
            texto += f", otro ojo {_cifra(d['ancho_del_otro_px'])} px"
        texto += ")"
    elif motivo is not None and motivo.startswith("solapa") and d is not None:
        texto += f" (IoU {formato_decimal(d['iou'], 2)})"
    return f"  Ojo {nombre}: " + texto


def redactar_informe(datos):
    """El texto del informe, hecho solo con lo que dicen los datos."""
    lineas = list(datos["entorno"])
    if not datos["imagenes"]:
        lineas.append("Sin imágenes.")
        return "\n".join(lineas)
    minimo = formato_decimal(datos["ajustes"]["umbral"], 2)
    for k, imagen in enumerate(datos["imagenes"]):
        if k > 0:
            lineas.append("")  # una línea en blanco entre imagen e imagen
        caras = imagen["caras"]
        if not caras:
            lineas.append(f"Imagen {imagen['numero']}: 0 caras. Ninguna candidata sobre {minimo}.")
        else:
            usables = sum(1 for c in caras for o in c["ojos"] if o["usable"])
            total = sum(len(c["ojos"]) for c in caras)
            descartadas = (plural(len(imagen["descartadas"]), "candidata descartada", "candidatas descartadas")
                           if imagen["ve_candidatas"] else "candidatas descartadas: no disponible")
            lineas.append(f"Imagen {imagen['numero']} ({imagen['ancho']} × {imagen['alto']}): {plural(len(caras), 'cara', 'caras')} · "
                          f"{plural(usables, 'ojo usable', 'ojos usables')} de {total} · {descartadas}.")
        solo_uno = []
        for cara in caras:
            notas = "".join(f" · {nota}" for nota in cara["notas"])
            lineas.append(f"Cara {cara['numero']} · {_texto_del_recuadro(cara['recuadro'])} · "
                          f"puntuación {formato_decimal(cara['puntuacion'], 2)}{notas}")
            lineas.extend(_linea_del_ojo(ojo) for ojo in cara["ojos"])
            buenos = [o for o in cara["ojos"] if o["usable"]]
            if not buenos:
                lineas.append(f"  Cara {cara['numero']}: ningún ojo usable")
            elif len(buenos) == 1:
                solo_uno.append((cara["numero"], buenos[0]["nombre"]))
        if imagen["ve_candidatas"]:
            for d in imagen["descartadas"]:
                lineas.append(f"Descartada: {_texto_del_recuadro(d['recuadro'])} · puntuación "
                              f"{formato_decimal(d['puntuacion'], 2)} (mínimo {minimo})")
        if caras:
            con_mascara = sum(1 for c in caras if c["mascara"] is not None)
            linea = f"Máscaras: {con_mascara}" + (" (una por cara)." if con_mascara else ".")
            for numero, nombre in solo_uno:
                linea += f" La de la cara {numero} solo lleva su ojo {nombre if nombre is not None else 'usable'}."
            lineas.append(linea)
    return "\n".join(lineas)


# --- el lote -----------------------------------------------------------------------------------------------------------------------

def procesar_lote(imagenes, detector, ajustes, entorno):
    """Lo que el nodo devuelve: máscaras por cara y por imagen, informe, datos y las dos cuentas."""
    ajustes = validar_ajustes(ajustes)
    for numero, imagen in enumerate(imagenes, start=1):
        for lado in ("ancho", "alto"):
            valor = imagen.get(lado) if isinstance(imagen, dict) else None
            if not (isinstance(valor, int) and not isinstance(valor, bool) and valor >= 1):
                raise ErrorDeEntrada(f"imagen {numero}: sin tamaño")
    resultados = []
    for numero, imagen in enumerate(imagenes, start=1):
        try:
            resultados.append(procesar_imagen(imagen, numero, detector, ajustes))
        except ErrorDelDetector as error:
            raise ErrorDelDetector(f"imagen {numero}: {error}") from error
    por_cara = [{"imagen": r["numero"], "cara": cara["numero"], "ventana": cara["ventana"]}
                for r in resultados for cara in r["caras"] if cara["ventana"] is not None]
    por_imagen = [{"imagen": r["numero"], "ventana": r["ventana"]} for r in resultados]
    if not por_cara:
        por_cara = [{"imagen": 1, "cara": 0, "ventana": None}]
    n_caras, n_ojos = _contar(resultados)
    datos = construir_datos(resultados, ajustes, entorno, por_cara)
    return {"mascaras_por_cara": por_cara, "mascara_por_imagen": por_imagen, "informe": redactar_informe(datos),
            "datos": serializar_datos(datos), "n_caras": n_caras, "n_ojos": n_ojos}
