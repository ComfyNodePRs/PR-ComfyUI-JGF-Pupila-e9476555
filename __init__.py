# SPDX-License-Identifier: GPL-3.0-or-later
"""La entrada de ComfyUI: carga la carpeta del repositorio como un paquete y le da los dos diccionarios que busca."""
from .src.pupila.nodo import NODE_CLASS_MAPPINGS, NODE_DISPLAY_NAME_MAPPINGS

__all__ = ["NODE_CLASS_MAPPINGS", "NODE_DISPLAY_NAME_MAPPINGS"]
