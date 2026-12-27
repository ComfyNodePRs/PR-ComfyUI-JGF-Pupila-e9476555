# SPDX-License-Identifier: GPL-3.0-or-later
"""Un escritor de PNG de biblioteca estándar, para probar el lector de `comprobar_red.py` con otro código que no sea el suyo.

No es una prueba (su nombre no empieza por `test_`).
"""
import struct
import zlib

FIRMA = b"\x89PNG\r\n\x1a\n"
CANALES = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}


def _trozo(tipo, datos):
    cuerpo = tipo + datos
    return struct.pack(">I", len(datos)) + cuerpo + struct.pack(">I", zlib.crc32(cuerpo) & 0xFFFFFFFF)


def _paeth(a, b, c):
    p = a + b - c
    pa, pb, pc = abs(p - a), abs(p - b), abs(p - c)
    return a if pa <= pb and pa <= pc else b if pb <= pc else c


def _filtrar(tipo, fila, anterior, bpp):
    salida = bytearray()
    for i, x in enumerate(fila):
        a = fila[i - bpp] if i >= bpp else 0
        b = anterior[i]
        c = anterior[i - bpp] if i >= bpp else 0
        pred = (0, a, b, (a + b) // 2, _paeth(a, b, c))[tipo]
        salida.append((x - pred) & 0xFF)
    return bytes([tipo]) + bytes(salida)


def png_bytes(ancho, alto, filas, tipo_de_color=2, profundidad=8, filtros=(0,), entrelazado=0, paleta=None, firma=FIRMA):
    """Un PNG con las `filas` dadas (cada una, `bytes` de `ancho × canales` valores). `filtros` se reparte por filas, en círculo."""
    canales = CANALES[tipo_de_color]
    bpp = canales * max(1, profundidad // 8)
    crudo, anterior = b"", bytes(len(filas[0]))
    for n, fila in enumerate(filas):
        crudo += _filtrar(filtros[n % len(filtros)], fila, anterior, bpp)
        anterior = fila
    ihdr = struct.pack(">IIBBBBB", ancho, alto, profundidad, tipo_de_color, 0, 0, entrelazado)
    trozos = _trozo(b"IHDR", ihdr)
    if paleta is not None:
        trozos += _trozo(b"PLTE", bytes(v for color in paleta for v in color))
    trozos += _trozo(b"IDAT", zlib.compress(crudo)) + _trozo(b"IEND", b"")
    return firma + trozos


def degradado(ancho, alto, canales=3):
    """Filas con valores que cambian en x, en y y en el canal, para que un filtro mal hecho se note."""
    return [bytes((x * 7 + y * 13 + c * 29) % 256 for x in range(ancho) for c in range(canales)) for y in range(alto)]
