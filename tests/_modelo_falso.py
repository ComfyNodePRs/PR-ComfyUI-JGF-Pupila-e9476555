# SPDX-License-Identifier: GPL-3.0-or-later
"""Un `insightface` y un `onnxruntime` de mentira, y una carpeta de modelos de mentira, para probar el adaptador.

No es una prueba (su nombre no empieza por `test_`). Nada de esto descarga, conecta ni usa modelos de verdad.
"""
import contextlib
import hashlib
import os
import sys
import tempfile
import types
from pathlib import Path
from unittest import mock

import _ruta  # noqa: F401
from pupila import adaptador

CONTENIDOS = {"det_10g.onnx": b"detector de mentira " * 50, "2d106det.onnx": b"106 puntos de mentira " * 30}


def huella_de(datos):
    return hashlib.sha256(datos).hexdigest().upper()


def tabla_de_serie(contenidos=None):
    return {nombre: huella_de(datos) for nombre, datos in (contenidos or CONTENIDOS).items()}


class SesionFalsa:
    def __init__(self, proveedores):
        self._proveedores = proveedores

    def get_providers(self):
        return list(self._proveedores)


class ModeloFalso:
    """Un modelo de `insightface` de mentira: tiene lo que el adaptador le pide (`session`, `prepare`, `detect` y `get`) y apunta
    cada llamada en `llamadas`. Lo que `detect` y `get` devuelven lo manda el `Mundo`."""

    def __init__(self, ruta, proveedores, mundo=None):
        self.ruta = ruta
        self.session = SesionFalsa(proveedores)
        self.mundo = mundo
        self.llamadas = []

    def prepare(self, ctx_id, **kwargs):
        self.llamadas.append(("prepare", ctx_id, dict(kwargs)))

    def detect(self, img, input_size=None, max_num=0, metric="default"):
        self.llamadas.append(("detect", img, input_size, max_num, metric))
        filas = self.mundo.detecciones(img, input_size) if self.mundo is not None else []
        return filas, None

    def get(self, img, face):
        self.llamadas.append(("get", img, tuple(face.bbox)))
        puntos = self.mundo.puntos(img, face) if self.mundo is not None else PUNTOS_DE_INDICE
        face["landmark_2d_106"] = puntos
        return puntos


PUNTOS_DE_INDICE = [[float(i), float(i)] for i in range(106)]


def puntos_de_una_cara(bbox, ancho_del_ojo=0.2, alto_del_ojo=0.07):
    """Una matriz de 106 × 2 de mentira para una cara: dos óvalos de 10 puntos donde el modelo real pone sus ojos (índices 33 a 42
    y 87 a 96, el primero a la izquierda) y el resto de los puntos en el centro de la cara."""
    import math
    x1, y1, x2, y2 = bbox
    ancho, alto = x2 - x1, y2 - y1
    matriz = [[x1 + ancho / 2, y1 + alto / 2] for _ in range(106)]
    for indices, cx in ((range(33, 43), x1 + 0.3 * ancho), (range(87, 97), x1 + 0.7 * ancho)):
        for k, i in enumerate(indices):
            angulo = 2 * math.pi * k / 10
            matriz[i] = [cx + ancho * ancho_del_ojo / 2 * math.cos(angulo), y1 + 0.4 * alto + alto * alto_del_ojo / 2 * math.sin(angulo)]
    return matriz


class Mundo:
    """Los dos paquetes falsos y la lista `eventos` donde apuntan lo que les hacen, en orden."""

    def __init__(self, version_insightface="0.7.3", version_onnxruntime="1.22.0", disponibles=("CPUExecutionProvider",),
                 proveedores_por_fichero=None, con_telemetria=True, telemetria_falla=False, get_model_da=None,
                 detecciones=None, puntos=None, falla_con=None, importa_albumentations=False):
        self.eventos = []
        self.detecciones = detecciones or (lambda img, input_size: [])
        self.puntos = puntos or (lambda img, face: PUNTOS_DE_INDICE)
        self.falla_con = falla_con or {}
        self.importa_albumentations = importa_albumentations
        self.modelos_creados = []
        self.llamadas_a_get_model = []
        self.proveedores_por_fichero = proveedores_por_fichero or {}
        self.get_model_da = get_model_da
        ort = types.ModuleType("onnxruntime")
        ort.__version__ = version_onnxruntime
        ort.get_available_providers = lambda: list(disponibles)
        if con_telemetria:
            def apagar():
                self.eventos.append("telemetría")
                if telemetria_falla:
                    raise RuntimeError("la telemetría no se deja")
            ort.disable_telemetry_events = apagar
        self.onnxruntime = ort
        ins = types.ModuleType("insightface")
        ins.__version__ = version_insightface
        ins.model_zoo = types.SimpleNamespace(get_model=self._get_model)
        self.insightface = ins

    def _get_model(self, ruta, **kwargs):
        nombre = os.path.basename(ruta)
        self.eventos.append(f"carga {nombre}")
        self.llamadas_a_get_model.append((ruta, kwargs))
        if self.importa_albumentations:                 # `insightface` carga `albumentations` por dentro
            sys.modules.setdefault("albumentations", types.ModuleType("albumentations"))
        if nombre in self.falla_con:
            raise self.falla_con[nombre]
        if self.get_model_da is not None:
            return self.get_model_da
        modelo = ModeloFalso(ruta, self.proveedores_por_fichero.get(nombre, kwargs.get("providers") or ["CPUExecutionProvider"]), self)
        self.modelos_creados.append(modelo)
        return modelo


@contextlib.contextmanager
def mundo(**cambios):
    """Entra con los dos paquetes falsos puestos, el entorno protegido y sin `albumentations` cargada."""
    m = Mundo(**cambios)
    with mock.patch.dict(sys.modules, {"onnxruntime": m.onnxruntime, "insightface": m.insightface}), \
            mock.patch.dict(os.environ):
        sys.modules.pop("albumentations", None)
        os.environ.pop(adaptador.VARIABLE_DE_ALBUMENTATIONS, None)
        adaptador._olvidar_el_proceso()
        yield m
    adaptador._olvidar_el_proceso()


@contextlib.contextmanager
def carpeta_de_modelos(contenidos=None, extra=None):
    """Una carpeta temporal con los dos ficheros de mentira (y los `extra` que se pidan, nombre → bytes)."""
    with tempfile.TemporaryDirectory() as raiz:
        carpeta = Path(raiz) / "buffalo_l"
        carpeta.mkdir()
        for nombre, datos in (contenidos or CONTENIDOS).items():
            (carpeta / nombre).write_bytes(datos)
        for nombre, datos in (extra or {}).items():
            (carpeta / nombre).write_bytes(datos)
        yield carpeta


def instantanea(carpeta):
    """Todo lo que hay en la carpeta, byte a byte: nombres, contenidos y fechas. Para G35."""
    cosas = {}
    for ruta in sorted(Path(carpeta).rglob("*")):
        relativa = str(ruta.relative_to(carpeta))
        cosas[relativa] = None if ruta.is_dir() else (ruta.read_bytes(), ruta.stat().st_mtime_ns)
    return cosas
