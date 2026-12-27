# SPDX-License-Identifier: GPL-3.0-or-later
"""El adaptador de buffalo_l: comprueba, carga, lee los puntos de los ojos y cuenta lo que ha hecho.

`insightface` y `onnxruntime` se importan solo dentro de las funciones, nunca al importar este módulo. Tampoco se importa
`numpy`: lo que hace falta de él se pide a los objetos que llegan, con sus propios métodos.
Con el modelo y los dos paquetes falsos se prueba todo; nada de esto descarga, escribe ni conecta.
"""
import os
import sys

from . import huellas
from .huellas import NOMBRES, ErrorDelModelo, formato_de_bytes

PROVEEDOR_PEDIDO = "CPUExecutionProvider"
VERSIONES_PROBADAS = {"insightface": "0.7.3", "onnxruntime": "1.22.0"}
# Con ella en «1», `albumentations` no pregunta en pypi.org si hay una versión nueva.
VARIABLE_DE_ALBUMENTATIONS = "NO_ALBUMENTATIONS_UPDATE"
_QUIEN = {"det_10g.onnx": "el detector", "2d106det.onnx": "el modelo de 106 puntos"}
# Los puntos del modelo de 106 que son los dos ojos: 10 puntos cada uno.
INDICES_DE_LOS_OJOS = (range(33, 43), range(87, 97))
# Lado del cuadrado que el detector da a cada pasada: la normal, 640; la ampliada, 1280.
TAMANOS_DE_ENTRADA = {"normal": (640, 640), "ampliada": (1280, 1280)}

# Lo que dura lo que dura el proceso de ComfyUI: la telemetría se apaga una vez; lo de la variable de `albumentations` se mira antes
# del primer `import insightface` y no se vuelve a mirar (después, `albumentations` ya está cargada por nosotros); las sesiones
# se guardan con la clave (carpeta, huellas calculadas) para reutilizarlas. Una sola entrada y sin cerrojo:
# Pupila supone un nodo a la vez; ComfyUI ejecuta un nodo cada vez.
_estado = {"telemetria_apagada": False, "avisos_de_la_variable": None, "sesiones": None}


def _olvidar_el_proceso():
    """Solo para las pruebas: todo esto es «una vez por proceso», y cada prueba es un proceso nuevo."""
    _estado.update(telemetria_apagada=False, avisos_de_la_variable=None, sesiones=None)


# --- la variable de albumentations ------------------------------------------------------------------------------------

def preparar_variable_de_albumentations():
    """Antes de `import insightface`: pone la variable si no estaba. Devuelve las líneas de aviso del informe."""
    avisos = []
    previa = os.environ.get(VARIABLE_DE_ALBUMENTATIONS)
    if previa is None:
        os.environ[VARIABLE_DE_ALBUMENTATIONS] = "1"
    elif previa != "1":
        avisos.append(f"Variable {VARIABLE_DE_ALBUMENTATIONS}: definida por ti: {previa}; la consulta puede ocurrir")
    if "albumentations" in sys.modules:
        avisos.append(f"Variable {VARIABLE_DE_ALBUMENTATIONS}: llega tarde, `albumentations` ya estaba cargada (otro nodo "
                      "importó `insightface` antes); la consulta puede haber ocurrido")
    return avisos


# --- la telemetría -------------------------------------------------------------------------------------------------------

def apagar_telemetria(onnxruntime):
    """Una vez por proceso, antes de crear ninguna sesión. Si no se puede, el modelo no se carga."""
    if _estado["telemetria_apagada"]:
        return
    version = getattr(onnxruntime, "__version__", "desconocida")
    mensaje = f"Pupila no carga el modelo: este `onnxruntime` (versión {version}) no permite apagar su telemetría"
    funcion = getattr(onnxruntime, "disable_telemetry_events", None)
    if not callable(funcion):
        raise ErrorDelModelo(mensaje)
    try:
        funcion()
    except Exception as error:  # noqa: BLE001 — el motivo, debajo
        # La función es de un paquete ajeno y no sé qué excepción lanza: cualquiera vale. Lo que no puede pasar nunca es
        # seguir con la telemetría encendida, así que cualquier fallo detiene la carga. El motivo no se pierde: va en el texto.
        raise ErrorDelModelo(f"{mensaje}. La llamada falló: {error}") from None
    _estado["telemetria_apagada"] = True


# --- qué ficheros valen --------------------------------------------------------------------------------------------------------

def _mensaje_de_rechazo(nombre, ruta, tamano, esperada, hallada, carpeta, propias):
    ruta_de_las_propias = os.path.join(carpeta, huellas.NOMBRE_DE_LAS_PROPIAS)
    esperada_texto = esperada if esperada is not None else "(Pupila no tiene anotada ninguna huella de serie para este fichero)"
    lineas = [
        f"Pupila no carga el modelo: la huella de {nombre} no coincide.",
        f"  Fichero:  {ruta} ({formato_de_bytes(tamano)} bytes)",
        f"  Esperada: {esperada_texto}",
        f"  Hallada:  {hallada}",
        "Pupila solo carga los ficheros cuya huella tiene anotada. Si no has cambiado tú el",
        "modelo, vuelve a obtener buffalo_l por tu cuenta: Pupila no descarga nada.",
        "Si es otra copia legítima, añade su huella en:",
        f"  {ruta_de_las_propias}   (una línea: nombre y huella; README, «Qué toca y a qué se conecta»)",
    ]
    if propias is not None:
        lineas.append(f"Huellas propias leídas: {len(propias['validas'])} válidas")
    return "\n".join(lineas)


def _linea_de_las_propias(propias, motivo):
    if motivo is not None:
        return f"Huellas propias: no se pudo leer ({motivo})"
    n, malas = propias["leidas"], propias["avisos"]
    texto = f"Huellas propias: {n} línea{'' if n == 1 else 's'} leída{'' if n == 1 else 's'}"
    if malas:
        detalle = "; ".join(f"línea {numero}: {motivo_}" for numero, motivo_ in malas)
        texto += f", {len(malas)} no cuent{'a' if len(malas) == 1 else 'an'} ({detalle})"
    else:
        texto += ", todas cuentan"
    if propias["pasa_del_tope"]:
        n = propias["lineas_leidas"]
        texto += (f". Se {'leyó' if n == 1 else 'leyeron'} {n} línea{'' if n == 1 else 's'}; "
                  f"el fichero pasa de {huellas._TOPE_DE_BYTES_DE_LAS_PROPIAS // 1024} KiB y el resto no se lee")
    elif propias["truncado"]:
        texto += f". Solo se leen las {huellas.TOPE_DE_LINEAS} primeras líneas; el fichero tiene {propias['lineas']}"
    return texto


def comprobar_los_ficheros(carpeta, de_serie):
    """Antes de cargar nada: la huella de los dos ficheros. Devuelve `{"rutas", "huellas" (las calculadas ahora), "linea_del_modelo",
    "atenciones", "linea_de_las_propias"}` o lanza `ErrorDelModelo` (todo o nada: el primer rechazo lo para todo)."""
    propias, motivo = huellas.leer_fichero_de_huellas_propias(carpeta)
    validas = propias["validas"] if propias is not None else []
    rutas, calculadas, trozos, atenciones = {}, {}, [], []
    for nombre in NOMBRES:
        ruta, hallada, tamano = huellas.examinar_fichero(carpeta, nombre)
        esperada = de_serie.get(nombre)
        veredicto = huellas.decidir_huella(nombre, hallada, esperada, validas)
        if veredicto["veredicto"] == "rechazada":
            raise ErrorDelModelo(_mensaje_de_rechazo(nombre, ruta, tamano, esperada, hallada, carpeta, propias))
        rutas[nombre] = ruta
        calculadas[nombre] = hallada
        if veredicto["veredicto"] == "correcta":
            estado = "huella correcta"
        else:
            estado = f"huella propia, no verificada por Pupila (línea {veredicto['linea']} de {huellas.NOMBRE_DE_LAS_PROPIAS})"
            atenciones.append(f"ATENCIÓN: la huella de {nombre} no es la de serie")
        trozos.append(f"{nombre} ({formato_de_bytes(tamano)} bytes) {estado}")
    linea_propias = None if (propias is None and motivo is None) else _linea_de_las_propias(propias, motivo)
    return {"rutas": rutas, "huellas": calculadas, "linea_del_modelo": "Modelo buffalo_l: " + " · ".join(trozos),
            "atenciones": atenciones, "linea_de_las_propias": linea_propias}


# --- el proveedor efectivo --------------------------------------------------------------------------------------------------------

def _proveedores_de(modelo):
    sesion = getattr(modelo, "session", None)
    leer = getattr(sesion, "get_providers", None)
    return list(leer()) if callable(leer) else None


def describir_proveedor(modelos, disponibles):
    """(línea «Proveedor: …», líneas de ATENCIÓN). `modelos` es `{nombre de fichero: modelo}`."""
    usados = {}
    for nombre in NOMBRES:
        lista = _proveedores_de(modelos[nombre])
        usados[nombre] = lista[0] if lista else "no se pudo leer"
    atenciones = [f"ATENCIÓN: se pidió {PROVEEDOR_PEDIDO} y {_QUIEN[nombre]} usa {usado}"
                  for nombre, usado in usados.items() if usado != PROVEEDOR_PEDIDO]
    distintos = set(usados.values())
    if len(distintos) == 1:
        (unico,) = distintos
        cabeza, usado_texto = unico, f"usado {unico} en los dos modelos"
    else:
        cabeza = "distinto en cada modelo"
        usado_texto = "usado " + " y ".join(f"{usado} en {_QUIEN[nombre]}" for nombre, usado in usados.items())
    extra = f"; disponibles: {', '.join(disponibles)}" if len(disponibles) > 1 else ""
    return f"Proveedor: {cabeza} (pedido {PROVEEDOR_PEDIDO}; {usado_texto}{extra})", atenciones


def _version_texto(paquete, version):
    probada = VERSIONES_PROBADAS[paquete]
    return f"{paquete} {version}" + ("" if version == probada else f" versión no probada (probada: {probada})")


# --- cargar ---------------------------------------------------------------------------------------------------------------------------

def _mensaje_de_importacion(paquete, error):
    """Si el paquete no está, que falta; si está y falla al importarse (una DLL, otro paquete que él necesita), por qué."""
    if isinstance(error, ModuleNotFoundError) and error.name == paquete:
        return f"falta {paquete}: instálalo en el entorno de tu ComfyUI; Pupila no instala nada"
    return f"{paquete} está instalado, pero no se puede importar: {error}"


def _crear_las_sesiones(insightface, rutas):
    """Las dos sesiones, cada una por su fichero y pidiendo CPU. Si una falla, ninguna queda: la que fue bien se tira."""
    modelos = {}
    for nombre in NOMBRES:
        try:
            modelo = insightface.model_zoo.get_model(rutas[nombre], providers=[PROVEEDOR_PEDIDO])
        except Exception as error:
            # `get_model` es de un paquete ajeno y falla con lo que sea (un `assert`, un error de `onnxruntime`): cualquiera
            # detiene la carga con un mensaje que nombra el fichero. Aquí sí se encadena (`from error`) para no perder la traza.
            raise ErrorDelModelo(f"Pupila no carga el modelo: insightface no pudo abrir {nombre} ({error})") from error
        if modelo is None:
            raise ErrorDelModelo(f"Pupila no carga el modelo: insightface no reconoce {nombre}")
        modelos[nombre] = modelo
    return modelos


def _cargar(carpeta, de_serie, reutilizar):
    """El orden fijo: carpeta; variable de `albumentations`; huella de los dos ficheros; `onnxruntime` y su telemetría;
    `insightface`; las dos sesiones (o las guardadas, si `reutilizar` y la carpeta y las huellas calculadas son las mismas);
    proveedor efectivo. El primer fallo lo para todo. La huella se calcula siempre."""
    if de_serie is None:
        de_serie = huellas.HUELLAS_DE_SERIE
    if not os.path.isdir(carpeta):
        raise ErrorDelModelo(f"Pupila no carga el modelo: no existe la carpeta {carpeta}. Pupila no descarga modelos: "
                             "pon tú ahí los dos ficheros de buffalo_l.")
    avisos_de_la_variable = _estado["avisos_de_la_variable"]
    if avisos_de_la_variable is None:
        avisos_de_la_variable = preparar_variable_de_albumentations()
    comprobacion = comprobar_los_ficheros(carpeta, de_serie)
    try:
        import onnxruntime
    except ImportError as error:
        raise ErrorDelModelo(_mensaje_de_importacion("onnxruntime", error)) from None
    apagar_telemetria(onnxruntime)
    try:
        import insightface
    except ImportError as error:
        raise ErrorDelModelo(_mensaje_de_importacion("insightface", error)) from None
    # `insightface` ya está importado (y con él `albumentations`): lo de la variable queda dicho para siempre. Antes de este punto
    # un fallo no deja nada recordado, y el siguiente intento lo vuelve a mirar desde cero.
    _estado["avisos_de_la_variable"] = avisos_de_la_variable
    clave = (carpeta, tuple(comprobacion["huellas"][nombre] for nombre in NOMBRES))
    guardadas = _estado["sesiones"]
    if reutilizar and guardadas is not None and guardadas["clave"] == clave:
        modelos = guardadas["modelos"]
    else:
        modelos = _crear_las_sesiones(insightface, comprobacion["rutas"])
        if reutilizar:
            _estado["sesiones"] = {"clave": clave, "modelos": modelos}
    leer_disponibles = getattr(onnxruntime, "get_available_providers", None)
    disponibles = list(leer_disponibles()) if callable(leer_disponibles) else []
    linea_del_proveedor, atenciones_del_proveedor = describir_proveedor(modelos, disponibles)
    entorno = ["Entorno: " + _version_texto("insightface", getattr(insightface, "__version__", "desconocida")) + " · "
               + _version_texto("onnxruntime", getattr(onnxruntime, "__version__", "desconocida"))]
    entorno += avisos_de_la_variable
    entorno.append(linea_del_proveedor)
    entorno += atenciones_del_proveedor
    entorno.append("Telemetría de onnxruntime: apagada (afecta a todo este ComfyUI)")
    if comprobacion["linea_de_las_propias"] is not None:
        entorno.append(comprobacion["linea_de_las_propias"])
    entorno.append(comprobacion["linea_del_modelo"])
    entorno += comprobacion["atenciones"]
    return {"detector": modelos["det_10g.onnx"], "puntos": modelos["2d106det.onnx"], "entorno": entorno}


def cargar_modelos(carpeta, de_serie=None):
    """Comprueba los dos ficheros, apaga la telemetría y crea las dos sesiones, **siempre**. Devuelve
    `{"detector", "puntos", "entorno"}`; `entorno` son las líneas que el núcleo copia al informe."""
    return _cargar(carpeta, de_serie, reutilizar=False)


def obtener_modelos(carpeta, de_serie=None):
    """Lo mismo que `cargar_modelos`, pero las sesiones se guardan y se reutilizan entre ejecuciones mientras la carpeta y las huellas
    **calculadas ahora** sean las mismas; si cambia algo, se crean de nuevo. La huella se calcula siempre, en cada llamada.
    Solo hay una entrada: la última carpeta. Si crear las sesiones falla, no se guarda nada y lo guardado antes se queda como estaba."""
    return _cargar(carpeta, de_serie, reutilizar=True)


# --- la matriz de puntos --------------------------------------------------------------------------------------------------------------

def comprobar_matriz_de_puntos(puntos):
    """Los 106 puntos del modelo, de dos números cada uno; si no, un error claro y no un `IndexError`."""
    try:
        filas = len(puntos)
        columnas = {len(fila) for fila in puntos}
    except TypeError:
        raise ErrorDelModelo("Pupila no lee este modelo: los puntos no son una matriz de 106 filas de 2 números") from None
    if filas != 106 or columnas != {2}:
        raise ErrorDelModelo(f"Pupila no lee este modelo: esperaba 106 puntos de 2 números y llegaron {filas} "
                             f"(columnas: {', '.join(str(c) for c in sorted(columnas)) or 'ninguna'}). "
                             "Este adaptador solo lee el modelo de 106 puntos (2d106det.onnx).")
    return puntos


# --- los ojos --------------------------------------------------------------------------------------------------------------------------

def leer_ojos(puntos):
    """Los dos ojos de la matriz de 106 puntos del modelo: los puntos 33 a 42 y 87 a 96, y ningún otro. Cada ojo es un
    `ojo_crudo`: el `contorno` de sus 10 puntos como tuplas de `float` y el `centro` en `None`. No toca la matriz."""
    comprobar_matriz_de_puntos(puntos)
    return [{"contorno": [(float(puntos[i][0]), float(puntos[i][1])) for i in indices], "centro": None}
            for indices in INDICES_DE_LOS_OJOS]


# --- la imagen y el detector ----------------------------------------------------------------------------------------------------------

def a_bgr_uint8(pixeles):
    """Una imagen de ComfyUI (alto × ancho × canales, de 0 a 1, en RGB) como la quiere `insightface`: alto × ancho × 3, de 0 a 255,
    en BGR, sin signo y contigua. Se pide todo a los métodos del propio objeto (un tensor de `torch` se pasa a `numpy` con
    `detach().cpu().numpy()`): aquí no se importa ni `torch` ni `numpy`. Con cuatro canales se quita el alfa."""
    if hasattr(pixeles, "detach"):
        pixeles = pixeles.detach().cpu().numpy()
    forma = tuple(pixeles.shape)
    if len(forma) != 3:
        raise ValueError(f"la imagen tiene {len(forma)} dimensiones y hacen falta 3 (alto × ancho × canales)")
    if forma[2] < 3:
        raise ValueError(f"la imagen tiene {forma[2]} canales y hacen falta al menos 3 (RGB)")
    invertida = pixeles[:, :, 2::-1]
    return (invertida * 255.0 + 0.5).clip(0.0, 255.0).astype("uint8", order="C")


class _CaraParaElModelo(dict):
    """Lo único que el modelo de 106 puntos le pide a una cara (`landmark.py`): leer `face.bbox` y escribir `face[nombre] = puntos`."""

    def __init__(self, bbox):
        super().__init__()
        self.bbox = bbox


def crear_detector(modelos, convertir=None):
    """La función `detector(imagen, modo, suelo)` que el núcleo espera, hecha con los dos modelos cargados.

    Por pasada: pide al detector el `suelo` como umbral y el cuadrado de entrada de esa pasada (640 o 1280), sin tope de caras;
    por cada fila `(x1, y1, x2, y2, puntuación)` pide al modelo de 106 puntos sus puntos y se queda con los dos ojos. Da `ve_candidatas`
    en verdadero: el detector enseña lo que puntúa por encima del suelo, aunque quede bajo el umbral del usuario. `convertir` pasa los
    `pixeles` de la imagen a lo que quiere `insightface`; se hace una vez por imagen aunque haya dos pasadas."""
    if convertir is None:
        convertir = a_bgr_uint8
    detector_, modelo_de_puntos = modelos["detector"], modelos["puntos"]
    ultima = {}

    def detector(imagen, modo, suelo):
        if modo not in TAMANOS_DE_ENTRADA:
            raise ValueError(f"Pupila no conoce la pasada «{modo}» (solo {' y '.join(TAMANOS_DE_ENTRADA)})")
        pixeles = imagen["pixeles"]
        if ultima.get("origen") is not pixeles:
            ultima["origen"], ultima["convertida"] = pixeles, convertir(pixeles)
        convertida = ultima["convertida"]
        detector_.prepare(0, det_thresh=suelo)
        filas, _puntos_clave = detector_.detect(convertida, input_size=TAMANOS_DE_ENTRADA[modo], max_num=0, metric="default")
        caras = []
        for fila in filas:
            recuadro = tuple(float(v) for v in fila[:4])
            matriz = modelo_de_puntos.get(convertida, _CaraParaElModelo(recuadro))
            caras.append({"recuadro": recuadro, "puntuacion": float(fila[4]), "ojos": leer_ojos(matriz)})
        return {"caras": caras, "ve_candidatas": True}

    return detector


def preparar_detector(carpeta, de_serie=None, convertir=None):
    """`(detector, entorno)`: los modelos (reutilizando las sesiones si se puede) y la función que el núcleo espera."""
    modelos = obtener_modelos(carpeta, de_serie)
    return crear_detector(modelos, convertir), modelos["entorno"]
