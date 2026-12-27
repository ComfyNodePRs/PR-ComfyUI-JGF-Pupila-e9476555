# SPDX-License-Identifier: GPL-3.0-or-later
"""Un `numpy` y un `torch` de mentira, con solo lo que usa el código de Pupila. No es una prueba (su nombre no empieza por `test_`).

Sirven para probar el flujo sin instalar nada. No prueban `numpy` ni `torch`: lo que `numpy` hace de verdad con un corte, un
producto o un `astype` se comprueba, cuando está instalado, en una prueba aparte (J, «con numpy de verdad»).
"""
import types


def _cortar(datos, claves):
    """Aplica un corte por eje (el primero a las filas, el segundo a las columnas…), como `datos[a, b, c]` de `numpy`."""
    primero, *resto = claves
    elegidos = datos[primero] if isinstance(primero, slice) else [datos[primero]]
    if not resto:
        return list(elegidos)
    return [_cortar(sub, resto) for sub in elegidos]


def _mapear(datos, funcion):
    return [_mapear(d, funcion) for d in datos] if isinstance(datos, list) else funcion(datos)


def _forma(datos):
    return (len(datos),) + (_forma(datos[0]) if datos and isinstance(datos[0], list) else ())


class Matriz:
    """Un `ndarray` de mentira, de listas anidadas: forma, corte con paso, `* número`, `+ número`, `clip`, `astype`, `copy`."""

    def __init__(self, datos, dtype="float32"):
        self.datos, self.dtype = datos, dtype

    @property
    def shape(self):
        return _forma(self.datos)

    @property
    def flags(self):
        return {"C_CONTIGUOUS": True}

    def __getitem__(self, clave):
        return Matriz(_cortar(self.datos, clave if isinstance(clave, tuple) else (clave,)), self.dtype)

    def __mul__(self, numero):
        return Matriz(_mapear(self.datos, lambda v: v * numero), self.dtype)

    def __add__(self, numero):
        return Matriz(_mapear(self.datos, lambda v: v + numero), self.dtype)

    def clip(self, minimo, maximo):
        return Matriz(_mapear(self.datos, lambda v: min(max(v, minimo), maximo)), self.dtype)

    def astype(self, dtype, order="K", copy=True):
        if dtype == "uint8":
            return Matriz(_mapear(self.datos, lambda v: int(v)), "uint8")      # como `numpy`: trunca hacia cero
        return Matriz(self.datos, dtype)

    def copy(self):
        return Matriz(_mapear(self.datos, lambda v: v), self.dtype)

    def tolist(self):
        return self.datos


class TensorFalso:
    """Un tensor de `torch` de mentira: forma, `[i]`, `[k, ys, xs] = tensor`, `.detach().cpu().numpy()` y `.tolist()`."""

    def __init__(self, datos, dtype="float32", forma=None):
        self.datos, self.dtype, self._forma = datos, dtype, forma

    @property
    def shape(self):
        return self._forma if self._forma is not None else _forma(self.datos)

    def __len__(self):
        return len(self.datos)

    def __getitem__(self, i):
        sub = self.datos[i]
        return TensorFalso(sub, self.dtype)

    def __setitem__(self, clave, valor):
        k, ys, xs = clave
        filas = valor.datos if isinstance(valor, TensorFalso) else valor
        plano = self.datos[k]
        filas_del_sitio = range(*ys.indices(len(plano)))
        if len(filas_del_sitio) != len(filas):             # como torch: la forma tiene que encajar
            raise ValueError(f"forma que no encaja: {len(filas_del_sitio)} filas y {len(filas)} valores")
        for fila, nueva in zip(filas_del_sitio, filas):
            columnas = range(*xs.indices(len(plano[fila])))
            if len(columnas) != len(nueva):
                raise ValueError(f"forma que no encaja: {len(columnas)} columnas y {len(nueva)} valores")
            for columna, v in zip(columnas, nueva):
                plano[fila][columna] = v

    def detach(self):
        return self

    def cpu(self):
        return self

    def numpy(self):
        return Matriz(self.datos, self.dtype)

    def tolist(self):
        return self.datos


def imagen_falsa(lote=1, alto=4, ancho=5, canales=3, valor=lambda b, y, x, c: 0.0):
    """Un IMAGE de ComfyUI de mentira: lote × alto × ancho × canales."""
    return TensorFalso([[[[valor(b, y, x, c) for c in range(canales)] for x in range(ancho)] for y in range(alto)]
                        for b in range(lote)], forma=(lote, alto, ancho, canales))


def torch_falso():
    """El módulo `torch` de mentira: `zeros`, `tensor`, `float32`."""
    modulo = types.ModuleType("torch")
    modulo.float32 = "float32"

    def ceros(forma, dtype=None):
        def datos(f):
            return [0.0] * f[0] if len(f) == 1 else [datos(f[1:]) for _ in range(f[0])]
        return TensorFalso(datos(tuple(forma)), dtype, forma=tuple(forma))

    modulo.zeros = ceros
    modulo.tensor = lambda datos, dtype=None: TensorFalso([list(f) for f in datos], dtype)
    return modulo


def folder_paths_falso(raiz):
    modulo = types.ModuleType("folder_paths")
    modulo.models_dir = str(raiz)
    return modulo
