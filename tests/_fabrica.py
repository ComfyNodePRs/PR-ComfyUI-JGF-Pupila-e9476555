# SPDX-License-Identifier: GPL-3.0-or-later
"""Caras y ojos inventados para las pruebas del núcleo (listas de números, nada de modelo)."""
import copy

import _ruta  # noqa: F401
from pupila import nucleo


def contorno(cx, cy, ancho, alto, puntos=8):
    """Un contorno de ojo: `puntos` vértices de un óvalo de `ancho` × `alto` centrado en (cx, cy)."""
    import math
    return [(cx + ancho / 2 * math.cos(2 * math.pi * k / puntos), cy + alto / 2 * math.sin(2 * math.pi * k / puntos))
            for k in range(puntos)]


def ojo_crudo(cx, cy, ancho, alto=None):
    return {"contorno": contorno(cx, cy, ancho, alto if alto is not None else ancho / 3), "centro": None}


def ojo_solo_centro(cx, cy):
    return {"contorno": None, "centro": (cx, cy)}


def cara_cruda(recuadro=(100, 100, 400, 480), puntuacion=0.9, ojos=None):
    if ojos is None:
        ojos = [ojo_crudo(190, 250, 60), ojo_crudo(310, 250, 60)]
    return {"recuadro": recuadro, "puntuacion": puntuacion, "ojos": ojos}


def ajustes(**cambios):
    base = {"margen": 0.2, "suavizado": 0.2, "umbral": 0.5, "ojo_minimo": 12, "ojos_dudosos": True, "busqueda": False}
    base.update(cambios)
    return base


def recuadro_de(ojo):
    xs = [x for x, _ in ojo["contorno"]]
    ys = [y for _, y in ojo["contorno"]]
    return (min(xs), min(ys), max(xs), max(ys))


def ojo_de_caja(x1, y1, x2, y2):
    """Un ojo crudo cuyo contorno ocupa justo la caja dada (8 puntos del perímetro de un rectángulo)."""
    xm, ym = (x1 + x2) / 2, (y1 + y2) / 2
    return {"contorno": [(x1, y1), (xm, y1), (x2, y1), (x2, ym), (x2, y2), (xm, y2), (x1, y2), (x1, ym)], "centro": None}


def imagen(ancho=1536, alto=1024, pixeles="a"):
    return {"ancho": ancho, "alto": alto, "pixeles": pixeles}


def detector_falso(por_pixeles, ampliada=None, ve_candidatas=True):
    """Un detector de mentira: da las caras que corresponden al contenido de `pixeles` (una clave de `por_pixeles`).

    `por_pixeles` es un diccionario clave → lista de caras crudas (o una lista, para todas las imágenes). `ampliada`, igual,
    para la segunda pasada (por defecto, las mismas). Anota cada llamada en `detector.llamadas`.
    """
    import copy
    llamadas = []

    def elegir(origen, imagen_):
        return origen[imagen_["pixeles"]] if isinstance(origen, dict) else origen

    def detector(imagen_, modo, suelo):
        llamadas.append((modo, suelo))
        origen = por_pixeles if modo == "normal" or ampliada is None else ampliada
        return {"caras": copy.deepcopy(elegir(origen, imagen_)), "ve_candidatas": ve_candidatas}

    detector.llamadas = llamadas
    return detector


def cara_del_ejemplo(recuadro, puntuacion, caja_a, caja_b):
    return cara_cruda(recuadro=recuadro, puntuacion=puntuacion, ojos=[ojo_de_caja(*caja_a), ojo_de_caja(*caja_b)])


def caras_del_ejemplo():
    """Las tres caras y la candidata del ejemplo del informe."""
    return [
        cara_del_ejemplo((612, 140, 912, 520), 0.97, (667, 253, 729, 279), (790, 251, 850, 278)),
        cara_del_ejemplo((130, 210, 340, 475), 0.95, (170, 285, 213, 304), (255, 284, 297, 303)),
        cara_del_ejemplo((1180, 400, 1330, 590), 0.71, (1240, 464, 1253, 477), (1262, 462, 1293, 477)),
        cara_cruda(recuadro=(40, 700, 74, 740), puntuacion=0.38,
                   ojos=[ojo_de_caja(45, 710, 55, 715), ojo_de_caja(60, 710, 70, 715)]),
    ]


ENTORNO_DEL_EJEMPLO = [
    "Entorno: insightface 0.7.3 · onnxruntime 1.22.0",
    "Proveedor: CPUExecutionProvider (pedido CPUExecutionProvider; usado CPUExecutionProvider en los dos modelos)",
    "Telemetría de onnxruntime: apagada (afecta a todo este ComfyUI)",
    "Modelo buffalo_l: det_10g.onnx (16 923 827 bytes) huella correcta · 2d106det.onnx (5 030 888 bytes) huella correcta",
]

INFORME_DEL_EJEMPLO = ENTORNO_DEL_EJEMPLO + [
    "Imagen 1 (1536 × 1024): 3 caras · 5 ojos usables de 6 · 1 candidata descartada.",
    "Cara 1 · recuadro x=612 y=140 ancho=300 alto=380 · puntuación 0,97",
    "  Ojo izquierda de la imagen: usable · recuadro x=667 y=253 ancho=62 alto=26",
    "  Ojo derecha de la imagen: usable · recuadro x=790 y=251 ancho=60 alto=27",
    "Cara 2 · recuadro x=130 y=210 ancho=210 alto=265 · puntuación 0,95",
    "  Ojo izquierda de la imagen: usable · recuadro x=170 y=285 ancho=43 alto=19",
    "  Ojo derecha de la imagen: usable · recuadro x=255 y=284 ancho=42 alto=19",
    "Cara 3 · recuadro x=1180 y=400 ancho=150 alto=190 · puntuación 0,71 · de perfil o girada",
    "  Ojo izquierda de la imagen: NO usable · contorno aplastado (ancho 13 px frente a 31 px del otro ojo)",
    "  Ojo derecha de la imagen: usable · recuadro x=1262 y=462 ancho=31 alto=15",
    "Descartada: recuadro x=40 y=700 ancho=34 alto=40 · puntuación 0,38 (mínimo 0,50)",
    "Máscaras: 3 (una por cara). La de la cara 3 solo lleva su ojo derecha de la imagen.",
]


def mandos(**cambios):
    return ajustes(**dict(dict(margen=0.0, suavizado=0.0), **cambios))


def cara_sencilla(x=100, y=100, ancho=150, alto=180, puntuacion=0.9, ancho_ojo=30):
    """Una cara cruda con dos ojos de `ancho_ojo` × 15 bien puestos dentro."""
    alto_ojo = min(15, ancho_ojo)
    return cara_del_ejemplo((x, y, x + ancho, y + alto), puntuacion,
                            (x + 30, y + 60, x + 30 + ancho_ojo, y + 60 + alto_ojo),
                            (x + 90, y + 60, x + 90 + ancho_ojo, y + 60 + alto_ojo))


def cara_con_ojos(ojos, recuadro=(100, 100, 400, 480), puntuacion=0.9, numero=1):
    """Una cara numerada con sus ojos ya preparados (`preparar_ojos`)."""
    cara = cara_cruda(recuadro=recuadro, puntuacion=puntuacion, ojos=ojos)
    cara["numero"] = numero
    cara["ojos"] = nucleo.preparar_ojos(cara)
    return cara


def con_estado(cara, **mandos):
    """La cara con el estado de cada ojo según `estado_del_ojo` (sin solape ni duda)."""
    copia = copy.deepcopy(cara)
    a = ajustes(**mandos)
    o0, o1 = copia["ojos"]
    copia["ojos"] = [nucleo.estado_del_ojo(o0, o1, copia, a), nucleo.estado_del_ojo(o1, o0, copia, a)]
    return copia
