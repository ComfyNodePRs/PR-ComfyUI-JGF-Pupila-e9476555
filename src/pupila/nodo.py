# SPDX-License-Identifier: GPL-3.0-or-later
"""La capa de ComfyUI: registra el nodo, pasa del tensor a listas y de las listas a tensores. No decide nada más.

`torch` y `folder_paths` se importan solo dentro de las funciones: el módulo se carga sin ellos y las pruebas lo ejercitan con falsos.
Ningún error se envuelve: lo que lanzan el adaptador y el núcleo (`ErrorDelModelo`, `ErrorDeEntrada`, `ErrorDelDetector`)
llega a ComfyUI tal cual y el usuario ve su mensaje entero.
"""
import os

from . import adaptador, nucleo

CARPETA_DEL_MODELO = ("insightface", "models", "buffalo_l")   # dentro de `models/` de ComfyUI: la que usa `insightface`


def carpeta_del_modelo(folder_paths):
    """`<models>/insightface/models/buffalo_l`, la carpeta donde se busca el modelo."""
    return os.path.join(folder_paths.models_dir, *CARPETA_DEL_MODELO)


def a_imagenes(imagen):
    """El IMAGE de ComfyUI (lote × alto × ancho × canales) como la lista de `imagen` que espera el núcleo. Los `pixeles` son el
    tensor de cada imagen tal cual: el adaptador los convierte cuando hace falta."""
    forma = tuple(int(n) for n in imagen.shape)
    if len(forma) != 4 or forma[3] < 3:
        raise nucleo.ErrorDeEntrada("imagen: se esperaba un lote de imágenes de alto × ancho × 3 canales y llegó uno de forma "
                                    + " × ".join(str(n) for n in forma))
    lote, alto, ancho, _canales = forma
    return [{"ancho": ancho, "alto": alto, "pixeles": imagen[i]} for i in range(lote)]


def a_mascaras(torch, entradas, alto, ancho):
    """Un MASK (una por entrada × alto × ancho, de 32 bits): ceros, con la ventana de cada entrada pegada en su sitio."""
    salida = torch.zeros((len(entradas), alto, ancho), dtype=torch.float32)
    for k, entrada in enumerate(entradas):
        ventana = entrada["ventana"]
        if ventana is not None:
            salida[k, ventana["y"]:ventana["y"] + ventana["alto"], ventana["x"]:ventana["x"] + ventana["ancho"]] = \
                torch.tensor(ventana["filas"], dtype=torch.float32)
    return salida


def ejecutar(imagen, mandos, preparar_detector, torch):
    """Lo que hace el nodo, con todo lo de fuera dado: mira la imagen y los mandos **antes** de tocar el modelo, prepara el detector
    (`preparar_detector()` da `(detector, entorno)`), deja trabajar al núcleo y devuelve las seis salidas."""
    imagenes = a_imagenes(imagen)
    ajustes = nucleo.validar_ajustes(mandos)
    detector, entorno = preparar_detector()
    resultado = nucleo.procesar_lote(imagenes, detector, ajustes, entorno)
    alto, ancho = int(imagen.shape[1]), int(imagen.shape[2])
    return (a_mascaras(torch, resultado["mascaras_por_cara"], alto, ancho),
            a_mascaras(torch, resultado["mascara_por_imagen"], alto, ancho),
            resultado["informe"], resultado["datos"], resultado["n_caras"], resultado["n_ojos"])


class Pupila:
    """El nodo: encuentra todos los ojos de una imagen, haya las caras que haya, y da máscaras para cualquier detallador."""

    CATEGORY = "Pupila"
    FUNCTION = "detectar"
    RETURN_TYPES = ("MASK", "MASK", "STRING", "STRING", "INT", "INT")
    RETURN_NAMES = ("mascaras_por_cara", "mascara_por_imagen", "informe", "datos", "n_caras", "n_ojos")

    @classmethod
    def INPUT_TYPES(cls):
        return {"required": {
            "imagen": ("IMAGE",),
            "margen": ("FLOAT", {"default": 0.0, "min": 0.0, "max": 1.0, "step": 0.01}),
            "suavizado": ("FLOAT", {"default": 0.2, "min": 0.0, "max": 1.0, "step": 0.01}),
            "ojo_minimo": ("INT", {"default": 12, "min": 0, "max": 1000, "step": 1}),
            "umbral": ("FLOAT", {"default": 0.5, "min": 0.0, "max": 1.0, "step": 0.01}),
            "ojos_dudosos": ("BOOLEAN", {"default": False, "label_on": "sí", "label_off": "no"}),
            "busqueda": ("BOOLEAN", {"default": False, "label_on": "sí", "label_off": "no"}),
        }}

    def detectar(self, imagen, margen, suavizado, ojo_minimo, umbral, ojos_dudosos, busqueda):
        import folder_paths
        import torch
        carpeta = carpeta_del_modelo(folder_paths)
        mandos = {"margen": margen, "suavizado": suavizado, "ojo_minimo": ojo_minimo, "umbral": umbral,
                  "ojos_dudosos": ojos_dudosos, "busqueda": busqueda}
        return ejecutar(imagen, mandos, lambda: adaptador.preparar_detector(carpeta), torch)


NODE_CLASS_MAPPINGS = {"Pupila": Pupila}
NODE_DISPLAY_NAME_MAPPINGS = {"Pupila": "Pupila"}
