# SPDX-License-Identifier: GPL-3.0-or-later
"""Ayudantes de las pruebas del repositorio y del código del paquete. No es una prueba.

Solo biblioteca estándar. Nada de aquí mira fuera del repositorio que se le da.
"""
import ast
import fnmatch
import hashlib
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

CABECERA = "SPDX-License-Identifier: GPL-3.0-or-later"
# La huella SHA-256 del texto oficial de la GPL-3.0 (gpl-3.0.txt, de gnu.org).
HUELLA_DE_LA_GPL_3 = "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"
PALABRAS_QUE_EL_NUCLEO_NO_DICE = ("buffalo", "insightface", "onnx")
# Carpetas que no son del repositorio cuando no hay lista de git y hay que recorrer el disco.
CARPETAS_QUE_SE_SALTAN = {".git", ".venv", "venv", "__pycache__", "node_modules", ".mypy_cache"}


# --- A1 ---------------------------------------------------------------------------------------

def problemas_de_licencia(contenido):
    """Los motivos por los que `contenido` (bytes) no es el texto oficial de la GPL-3.0, sin tocar; lista vacía si lo es."""
    huella = hashlib.sha256(contenido).hexdigest()
    return [] if huella == HUELLA_DE_LA_GPL_3 else [f"su huella es {huella} y la del texto oficial es {HUELLA_DE_LA_GPL_3}"]


# --- A2 ---------------------------------------------------------------------------------------

def tiene_cabecera(texto):
    """Verdadero si la primera línea es un comentario que empieza con la cabecera."""
    primera = texto.split("\n", 1)[0]
    if not primera.startswith("#"):
        return False
    return primera.lstrip("#").strip().startswith(CABECERA)


# --- La lista de ficheros del repositorio (A8) -------------------------------------------------

def entorno_de_git_aislado(carpeta_temporal, base=None):
    """El entorno con el que las pruebas llaman a `git`: ni lee ni escribe la configuración del usuario.

    Su casa y su configuración están dentro de `carpeta_temporal`, la global es `os.devnull` y la del sistema se apaga.
    """
    entorno = dict(os.environ if base is None else base)
    casa = Path(carpeta_temporal) / "casa-de-git"
    casa.mkdir(parents=True, exist_ok=True)
    entorno.update(HOME=str(casa), XDG_CONFIG_HOME=str(casa / "config"), GIT_CONFIG_GLOBAL=os.devnull,
                   GIT_CONFIG_NOSYSTEM="1")
    return entorno


def ficheros_del_disco(raiz):
    """Todos los ficheros que hay en `raiz`, menos los de las carpetas que no son del repositorio, rastreados por git o no."""
    raiz = Path(raiz)
    return sorted(
        ruta.relative_to(raiz).as_posix()
        for ruta in raiz.rglob("*")
        if ruta.is_file() and not (set(ruta.relative_to(raiz).parts[:-1]) & CARPETAS_QUE_SE_SALTAN)
    )


def _patrones_del_gitignore(raiz):
    ruta = Path(raiz) / ".gitignore"
    if not ruta.is_file():
        return []
    lineas = [l.strip() for l in ruta.read_text(encoding="utf-8", errors="replace").split("\n")]
    return [l for l in lineas if l and not l.startswith(("#", "!"))]       # sin negaciones: el `.gitignore` de Pupila no las usa


def _ignorada(ruta, patrones):
    """Si un `.gitignore` sencillo (nombres, `carpeta/`, rutas con `/`, comodines de `fnmatch`) deja fuera `ruta`."""
    partes = ruta.split("/")
    for patron in patrones:
        solo_carpeta = patron.endswith("/")
        patron = patron.rstrip("/")
        if patron.startswith("/") or "/" in patron:
            patron = patron.lstrip("/")
            hasta = len(partes) if not solo_carpeta else len(partes) - 1
            if any(fnmatch.fnmatchcase("/".join(partes[:i]), patron) for i in range(1, hasta + 1)):
                return True
        else:
            hasta = len(partes) if not solo_carpeta else len(partes) - 1
            if any(fnmatch.fnmatchcase(parte, patron) for parte in partes[:hasta]):
                return True
    return False


def ficheros_del_zip(raiz):
    """Lo que lleva el repositorio, y por tanto el zip: los ficheros que git rastrea o que aún no ha rastreado pero no ignora, y
    sin git, los del disco que el `.gitignore` no deja fuera. Nunca lo que el sistema deje en la carpeta (un `.DS_Store`)."""
    raiz = Path(raiz)
    rutas = None
    if (raiz / ".git").exists():
        try:
            with tempfile.TemporaryDirectory() as carpeta:
                resultado = subprocess.run(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=raiz,
                                           capture_output=True, check=True, timeout=60, env=entorno_de_git_aislado(carpeta))
            rutas = {r for r in resultado.stdout.decode("utf-8").split("\0") if r}
        except (OSError, subprocess.SubprocessError):
            rutas = None
    if rutas is None:
        patrones = _patrones_del_gitignore(raiz)
        rutas = {r for r in ficheros_del_disco(raiz) if not _ignorada(r, patrones)}
    return sorted(r for r in rutas
                  if (raiz / r).is_file() and not (set(r.split("/")[:-1]) & CARPETAS_QUE_SE_SALTAN))


def _importaciones(fuente):
    """Los nombres de módulo que importa `fuente`, con su línea. Si no se puede analizar, las busca por su texto."""
    encontrados = []
    try:
        arbol = ast.parse(fuente)
    except SyntaxError:
        for numero, linea in enumerate(fuente.split("\n"), 1):
            m = re.match(r"\s*(?:import|from)\s+([\w.]+)", linea)
            if m:
                encontrados.append((m.group(1), numero))
        return encontrados
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            encontrados += [(a.name, nodo.lineno) for a in nodo.names]
        elif isinstance(nodo, ast.ImportFrom):
            encontrados.append((("." * nodo.level) + (nodo.module or ""), nodo.lineno))
    return encontrados


# --- A10 --------------------------------------------------------------------------------------

def problemas_del_nucleo(fuente):
    """Los motivos por los que `fuente` no es un núcleo limpio: un import que no es de la biblioteca estándar,
    un import del propio paquete, o una de las palabras que el núcleo no dice."""
    problemas = []
    for modulo, linea in _importaciones(fuente):
        if modulo.startswith("."):
            problemas.append(f"línea {linea}: importa del propio paquete ({modulo})")
        elif modulo.split(".")[0] not in sys.stdlib_module_names:
            problemas.append(f"línea {linea}: importa {modulo}, que no es de la biblioteca estándar")
    minuscula = fuente.lower()
    for palabra in PALABRAS_QUE_EL_NUCLEO_NO_DICE:
        if palabra in minuscula:
            problemas.append(f"dice «{palabra}», que el núcleo no dice")
    return problemas


# --- A9, A12, A13, A20: el código del paquete, mirado con `ast` ------------------------------------

def _nombre_con_puntos(nodo):
    """`a.b.c` de una llamada o un atributo; `None` si no es un nombre con puntos."""
    partes = []
    while isinstance(nodo, ast.Attribute):
        partes.append(nodo.attr)
        nodo = nodo.value
    if isinstance(nodo, ast.Name):
        partes.append(nodo.id)
        return ".".join(reversed(partes))
    return None


def _raices_importadas(nodo):
    """Los módulos (por su primera palabra) que importa un nodo `Import` o `ImportFrom`."""
    if isinstance(nodo, ast.Import):
        return [alias.name.split(".")[0] for alias in nodo.names]
    if isinstance(nodo, ast.ImportFrom) and nodo.level == 0 and nodo.module:
        return [nodo.module.split(".")[0]]
    return []


def problemas_de_red(fuente):
    """A9: imports de `socket`, `urllib`, `http`, `requests` y llamadas a `download`; lista de motivos."""
    arbol, problemas = ast.parse(fuente), []
    for nodo in ast.walk(arbol):
        for raiz in _raices_importadas(nodo):
            if raiz in ("socket", "urllib", "http", "requests"):
                problemas.append(f"línea {nodo.lineno}: importa {raiz}")
        if isinstance(nodo, ast.Call):
            nombre = _nombre_con_puntos(nodo.func) or (nodo.func.attr if isinstance(nodo.func, ast.Attribute) else "")
            if "download" in nombre.lower() or any(k.arg and "download" in k.arg.lower() for k in nodo.keywords):
                problemas.append(f"línea {nodo.lineno}: llama a download")
    return problemas


def problemas_de_llamadas_prohibidas(fuente):
    """A12: `torch.load`, `torch.jit.*`, `torch.hub.*`, `numpy.load` (o `np.load`) y `FaceAnalysis(...)`."""
    problemas = []
    for nodo in ast.walk(ast.parse(fuente)):
        if not isinstance(nodo, ast.Call):
            continue
        nombre = _nombre_con_puntos(nodo.func) or ""
        ultimo = nombre.split(".")[-1]
        if (nombre in ("torch.load", "numpy.load", "np.load") or nombre.startswith(("torch.jit.", "torch.hub."))
                or ultimo == "FaceAnalysis"):
            problemas.append(f"línea {nodo.lineno}: llama a {nombre}")
    return problemas


def problemas_de_importacion_en_el_modulo(fuente, nombres=("insightface", "onnxruntime")):
    """A13: `import insightface` o `import onnxruntime` (o los `nombres` que se den) fuera del cuerpo de una función (a nivel de
    módulo o de clase)."""
    problemas = []

    def mirar(nodos):
        for nodo in nodos:
            if isinstance(nodo, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            for raiz in _raices_importadas(nodo):
                if raiz in nombres:
                    problemas.append(f"línea {nodo.lineno}: importa {raiz} fuera de una función")
            for campo in ("body", "orelse", "finalbody", "handlers"):
                mirar(getattr(nodo, campo, []) or [])

    mirar(ast.parse(fuente).body)
    return problemas


_MODOS_QUE_ESCRIBEN = set("wax+")
_LLAMADAS_QUE_ESCRIBEN = {"os.remove", "os.rename", "os.replace"}


def problemas_de_escritura(fuente):
    """A20: `open` con modo `w`, `a`, `x` o `+` (o con un modo que no se puede leer en el código), `write_text`,
    `write_bytes`, `os.remove`, `os.rename`, `os.replace` y todo `shutil.*`."""
    problemas = []
    for nodo in ast.walk(ast.parse(fuente)):
        if not isinstance(nodo, ast.Call):
            continue
        nombre = _nombre_con_puntos(nodo.func) or ""
        ultimo = nombre.split(".")[-1] if nombre else (nodo.func.attr if isinstance(nodo.func, ast.Attribute) else "")
        if nombre in ("open", "io.open") or ultimo == "open":
            modo = nodo.args[1] if len(nodo.args) > 1 else next((k.value for k in nodo.keywords if k.arg == "mode"), None)
            if nombre not in ("open", "io.open"):          # `p.open('w')` (pathlib) lleva el modo el primero
                modo = nodo.args[0] if nodo.args and not (modo is not None and isinstance(nodo.args[0], ast.Name)) else modo
            if modo is None:
                continue                                   # sin modo: lectura de texto
            if not (isinstance(modo, ast.Constant) and isinstance(modo.value, str)):
                problemas.append(f"línea {nodo.lineno}: open con un modo que no es un texto fijo")
            elif _MODOS_QUE_ESCRIBEN & set(modo.value):
                problemas.append(f"línea {nodo.lineno}: open con modo {modo.value!r}")
        elif ultimo in ("write_text", "write_bytes"):
            problemas.append(f"línea {nodo.lineno}: llama a {ultimo}")
        elif nombre in _LLAMADAS_QUE_ESCRIBEN or nombre.startswith("shutil."):
            problemas.append(f"línea {nodo.lineno}: llama a {nombre}")
    return problemas


# --- I2: una línea con partes que cambian ----------------------------------------------------------------------------------------

def encaja_con_plantilla(plantilla, real):
    """Verdadero si `real` es la `plantilla` con cada `<…>` sustituido por algo (al menos un carácter); el resto, literal."""
    trozos = re.split(r"<[^<>]*>", plantilla)
    return re.fullmatch(".+?".join(re.escape(t) for t in trozos), real, re.DOTALL) is not None


# --- I4: la regla de la casa -------------------------------------------------------------------------------------------------

PALABRAS_DE_UNA_RAZON = 5


def _es_ancho(manejador):
    def nombre(nodo):
        return nodo.id if isinstance(nodo, ast.Name) else getattr(nodo, "attr", None)

    tipo = manejador.type
    if tipo is None:
        return True
    candidatos = tipo.elts if isinstance(tipo, ast.Tuple) else [tipo]
    return any(nombre(c) in ("Exception", "BaseException") for c in candidatos)


def excepciones_sin_razon(fuente):
    """Las líneas de los `except` anchos (`except:`, `Exception`, `BaseException`, solos o en una tupla) que no llevan escrita su
    razón: un comentario de al menos 5 palabras en la misma línea, en las líneas de comentario pegadas por encima o en las que
    siguen al `except` antes de su primera instrucción."""
    import io
    import tokenize
    lineas = fuente.split("\n")
    comentarios = {}
    for ficha in tokenize.generate_tokens(io.StringIO(fuente).readline):
        if ficha.type == tokenize.COMMENT:
            comentarios[ficha.start[0]] = ficha.string.lstrip("#").strip()

    def solo_comentario(numero):
        return 1 <= numero <= len(lineas) and lineas[numero - 1].strip().startswith("#")

    sin_razon = []
    for nodo in ast.walk(ast.parse(fuente)):
        if not (isinstance(nodo, ast.ExceptHandler) and _es_ancho(nodo)):
            continue
        textos = [comentarios.get(nodo.lineno, "")]
        arriba = nodo.lineno - 1
        while solo_comentario(arriba):
            textos.append(comentarios[arriba])
            arriba -= 1
        abajo = nodo.lineno + 1
        while abajo < nodo.body[0].lineno and solo_comentario(abajo):
            textos.append(comentarios[abajo])
            abajo += 1
        if len(" ".join(textos).split()) < PALABRAS_DE_UNA_RAZON:
            sin_razon.append(nodo.lineno)
    return sorted(sin_razon)


# --- A3 a A6, A15: el `pyproject.toml` -----------------------------------------------

def _quitar_comentario(linea):
    """La línea sin su comentario TOML (`#` fuera de una cadena entre comillas dobles)."""
    dentro, escapado = False, False
    for i, c in enumerate(linea):
        if escapado:
            escapado = False
        elif c == "\\" and dentro:
            escapado = True
        elif c == '"':
            dentro = not dentro
        elif c == "#" and not dentro:
            return linea[:i]
    return linea


def _equilibrada(texto):
    """¿Están cerrados los corchetes y las llaves de `texto` (fuera de las cadenas)?"""
    nivel, dentro, escapado = 0, False, False
    for c in texto:
        if escapado:
            escapado = False
        elif c == "\\" and dentro:
            escapado = True
        elif c == '"':
            dentro = not dentro
        elif not dentro and c in "[{":
            nivel += 1
        elif not dentro and c in "]}":
            nivel -= 1
    return nivel <= 0


def _partir(texto, separador=","):
    """`texto` partido por `separador` en el primer nivel (fuera de cadenas, corchetes y llaves)."""
    trozos, actual, nivel, dentro, escapado = [], "", 0, False, False
    for c in texto:
        if escapado:
            escapado = False
        elif c == "\\" and dentro:
            escapado = True
        elif c == '"':
            dentro = not dentro
        elif not dentro and c in "[{":
            nivel += 1
        elif not dentro and c in "]}":
            nivel -= 1
        elif not dentro and nivel == 0 and c == separador:
            trozos.append(actual)
            actual = ""
            continue
        actual += c
    if actual.strip():
        trozos.append(actual)
    return trozos


def _valor_toml(texto):
    texto = texto.strip()
    if texto.startswith('"') and texto.endswith('"') and len(texto) >= 2:
        import json
        return json.loads(texto)
    if texto.startswith("[") and texto.endswith("]"):
        return [_valor_toml(t) for t in _partir(texto[1:-1])]
    if texto.startswith("{") and texto.endswith("}"):
        tabla = {}
        for par in _partir(texto[1:-1]):
            clave, _, valor = par.partition("=")
            tabla[clave.strip()] = _valor_toml(valor)
        return tabla
    if texto in ("true", "false"):
        return texto == "true"
    if re.fullmatch(r"-?[0-9]+", texto):
        return int(texto)
    raise ValueError(f"valor de TOML que el lector mínimo no entiende: {texto!r}")


def _toml_minimo(texto):
    """Lo justo de TOML para el `pyproject.toml` de Pupila (Python 3.10 no trae `tomllib`): tablas, cadenas, enteros,
    booleanos, listas (también en varias líneas) y tablas en línea. Lo demás es un `ValueError`."""
    datos, actual, pendiente = {}, None, ""
    actual = datos
    for linea in texto.split("\n"):
        linea = (pendiente + " " + _quitar_comentario(linea).strip()).strip() if pendiente else _quitar_comentario(linea).strip()
        if not linea:
            continue
        if not pendiente and linea.startswith("["):
            actual = datos
            for parte in linea.strip("[] ").split("."):
                actual = actual.setdefault(parte.strip(), {})
            continue
        clave, igual, valor = linea.partition("=")
        if not igual:
            raise ValueError(f"línea de TOML que el lector mínimo no entiende: {linea!r}")
        if not _equilibrada(valor):
            pendiente = linea
            continue
        pendiente = ""
        actual[clave.strip()] = _valor_toml(valor)
    if pendiente:
        raise ValueError("TOML sin cerrar")
    return datos


def leer_toml(texto, forzar_el_minimo=False):
    """El TOML de `texto` como diccionario: con `tomllib` si hay (Python 3.11 o más) y, si no, con el lector mínimo."""
    if not forzar_el_minimo:
        try:
            import tomllib
        except ImportError:
            pass
        else:
            return tomllib.loads(texto)
    return _toml_minimo(texto)


def _campo(datos, *camino):
    for clave in camino:
        if not isinstance(datos, dict) or clave not in datos:
            return None
        datos = datos[clave]
    return datos


def problemas_de_licencia_del_pyproject(datos):
    """A3: `license` tiene que ser `{ file = "LICENSE" }` (o `{ text = "…" }`): el registro rechaza la cadena sola."""
    licencia = _campo(datos, "project", "license")
    if licencia is None:
        return ['license: falta; tiene que ser { file = "LICENSE" }']
    if isinstance(licencia, dict) and set(licencia) == {"file"} and licencia["file"] == "LICENSE":
        return []
    if isinstance(licencia, dict) and set(licencia) == {"text"} and isinstance(licencia["text"], str) and licencia["text"].strip():
        return []
    if isinstance(licencia, str):
        return [f'license = "{licencia}": el registro rechaza la cadena sola; tiene que ser {{ file = "LICENSE" }}']
    return ['license: tiene que ser { file = "LICENSE" } o { text = "…" } y nada más']


def problemas_del_nombre(nombre):
    """A4: menos de 100 caracteres; letras, números, «-», «_» y «.»; sin dos signos seguidos; sin empezar por número;
    sin «comfyui». Las mayúsculas valen (el registro compara sin ellas)."""
    if not isinstance(nombre, str):
        return ["name: no es un texto"]
    if nombre == "":
        return ["name: está vacío"]
    problemas = []
    if len(nombre) >= 100:
        problemas.append(f"name: tiene {len(nombre)} caracteres y tiene que tener menos de 100")
    if re.search(r"[^A-Za-z0-9._-]", nombre):
        problemas.append("name: lleva algún carácter que no es letra, número, «-», «_» o «.»")
    if re.search(r"[._-]{2}", nombre):
        problemas.append("name: lleva dos signos seguidos")
    if nombre[0].isdigit():
        problemas.append("name: empieza por un número")
    if "comfyui" in nombre.lower():
        problemas.append("name: lleva «comfyui»")
    return problemas


def problemas_de_version(version):
    """A5: tres partes, X.Y.Z, sin ceros a la izquierda ni sufijos."""
    if isinstance(version, str) and re.fullmatch(r"(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)", version):
        return []
    return [f"version = {version!r}: tiene que ser X.Y.Z, tres números y nada más"]


_URL_DE_GITHUB = re.compile(r"https://github\.com/[A-Za-z0-9-]+/[A-Za-z0-9._-]+")


def problemas_de_publicacion(datos):
    """A6: `[project.urls] Repository` y `[tool.comfy] PublisherId`, los dos y con valor; la URL, de un repositorio de GitHub."""
    problemas = []
    url = _campo(datos, "project", "urls", "Repository")
    publicador = _campo(datos, "tool", "comfy", "PublisherId")
    if not (isinstance(url, str) and url.strip()):
        problemas.append("[project.urls] Repository: falta o está vacío")
    elif not _URL_DE_GITHUB.fullmatch(url):
        problemas.append(f"[project.urls] Repository = {url!r}: tiene que ser https://github.com/<usuario>/<repositorio>")
    if not (isinstance(publicador, str) and publicador.strip()):
        problemas.append("[tool.comfy] PublisherId: falta o está vacío")
    return problemas


_PAQUETES_DE_FUERA = ("insightface", "onnxruntime", "comfyui")


def problemas_de_dependencias(datos):
    """A15: `dependencies` ausente o vacía. Nombra los tres que no se declaran nunca."""
    dependencias = _campo(datos, "project", "dependencies")
    if dependencias is None or dependencias == []:
        return []
    if not isinstance(dependencias, list):
        return ["dependencies: tiene que ser una lista, y vacía"]
    problemas = []
    for dep in dependencias:
        nombre = re.match(r"[A-Za-z0-9._-]+", str(dep).strip())
        nombre = nombre.group(0).lower().replace("_", "-") if nombre else ""
        if nombre.startswith(_PAQUETES_DE_FUERA):
            problemas.append(f"dependencies: {dep!r}; ese paquete no se declara")
        else:
            problemas.append(f"dependencies: {dep!r}; la lista tiene que quedar vacía")
    return problemas


# --- A11: la lista blanca de importaciones por capa -----------------------------------------------------

CAPAS = {
    # capa: (de fuera que puede importar, del propio paquete que puede importar)
    "nucleo": (set(), set()),
    "huellas": (set(), set()),
    "paquete": (set(), set()),
    "adaptador": ({"numpy", "insightface", "onnxruntime"}, {"huellas"}),
    "comfyui": ({"torch", "numpy", "folder_paths"}, {"adaptador", "nucleo"}),
    "entrada": (set(), {"nodo"}),
    "vigilante": ({"numpy"}, {"adaptador"}),       # `comprobar_red.py`: biblioteca estándar, numpy dentro de una función y el adaptador
}
_CAPA_DE_CADA_FICHERO = {
    "src/pupila/nucleo.py": "nucleo", "src/pupila/huellas.py": "huellas", "src/pupila/__init__.py": "paquete",
    "src/pupila/adaptador.py": "adaptador", "src/pupila/nodo.py": "comfyui", "__init__.py": "entrada",
    "comprobar_red.py": "vigilante",
}


def capa_de(ruta):
    """La capa de un `.py` del paquete, o `None` si no tiene (un fichero nuevo falla hasta que se le dé una)."""
    return _CAPA_DE_CADA_FICHERO.get(ruta.replace("\\", "/"))


def _importaciones_para_las_capas(arbol):
    """`(linea, modulo, relativo)` de cada `import`, `from … import` y `__import__`/`import_module` con texto literal."""
    for nodo in ast.walk(arbol):
        if isinstance(nodo, ast.Import):
            for alias in nodo.names:
                yield nodo.lineno, alias.name, False
        elif isinstance(nodo, ast.ImportFrom):
            base = nodo.module or ""
            if nodo.level or base in ("pupila", "src.pupila") or base.startswith(("pupila.", "src.pupila.")):
                yield from ((nodo.lineno, (base + "." + a.name) if base else a.name, True) for a in nodo.names) \
                    if (base in ("", "pupila", "src.pupila")) else [(nodo.lineno, base, True)]
            else:
                yield nodo.lineno, base, False
        elif isinstance(nodo, ast.Call):
            nombre = _nombre_con_puntos(nodo.func) or ""
            if (nombre == "__import__" or nombre.endswith(".import_module")) and nodo.args \
                    and isinstance(nodo.args[0], ast.Constant) and isinstance(nodo.args[0].value, str):
                yield nodo.lineno, nodo.args[0].value, False


def _nombre_interno(modulo):
    """`nucleo` de `nucleo.sub`, `pupila.nucleo` o `src.pupila.nucleo`; `None` si el módulo no es del paquete."""
    for prefijo in ("src.pupila.", "pupila."):
        if modulo.startswith(prefijo):
            return modulo[len(prefijo):].split(".")[0]
    if modulo in ("pupila", "src.pupila", "src"):
        return ""
    return None


def problemas_de_capa(fuente, capa):
    """A11: lo que `fuente` importa de más para su `capa`, un motivo por cada uno, con su línea."""
    try:
        arbol = ast.parse(fuente)
    except SyntaxError as e:
        return [f"línea {e.lineno or 1}: no se puede analizar ({e.msg})"]
    de_fuera, internos = CAPAS[capa]
    problemas = []
    for linea, modulo, relativo in _importaciones_para_las_capas(arbol):
        if relativo:
            interno = _nombre_interno(modulo) if _nombre_interno(modulo) is not None else modulo.split(".")[0]
            if interno not in internos:
                problemas.append(f"línea {linea}: importa {interno or modulo}, del propio paquete, y la capa {capa} no puede")
            continue
        raiz = modulo.split(".")[0]
        interno = _nombre_interno(modulo)
        if interno is not None:
            if interno not in internos:
                problemas.append(f"línea {linea}: importa {interno or modulo}, del propio paquete, y la capa {capa} no puede")
        elif raiz not in sys.stdlib_module_names and raiz not in de_fuera:
            problemas.append(f"línea {linea}: importa {modulo}, que la capa {capa} no admite")
    return problemas


def problemas_de_las_capas(raiz, rutas):
    """A11 sobre un conjunto de rutas: un mensaje `ruta:línea: motivo` por cada fallo; un `.py` sin capa también falla."""
    raiz, problemas = Path(raiz), []
    for ruta in rutas:
        if not ruta.endswith(".py"):
            continue
        capa = capa_de(ruta)
        if capa is None:
            problemas.append(f"{ruta}: sin capa; hay que decir a cuál pertenece en _repositorio.py")
            continue
        fuente = (raiz / ruta).read_text(encoding="utf-8")
        for motivo in problemas_de_capa(fuente, capa):
            m = re.match(r"línea (\d+): (.*)", motivo)
            problemas.append(f"{ruta}:{m.group(1)}: {m.group(2)}")
    return problemas


# --- A14: el flujo de publicación -------------------------------------------------------------

_TOKENS_ESCRITOS = re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|glpat-[A-Za-z0-9_-]{20,})")
_CLAVE_DE_SECRETO = re.compile(r"^\s*(?:-\s*)?([\w-]*(?:token|password|passwd|secret|api[_-]?key)[\w-]*)\s*:\s*(\S.*?)\s*$", re.IGNORECASE)
_SECRETO_BIEN_DICHO = re.compile(r"\$\{\{\s*secrets\.[A-Za-z0-9_]+\s*\}\}")
_USES = re.compile(r"^\s*(?:-\s*)?uses:\s*(\S+)")


def problemas_del_flujo(texto):
    """A14: cada `uses:` fijado a un commit de 40 caracteres hexadecimales y ningún token escrito (solo `${{ secrets.… }}`)."""
    problemas = []
    for numero, linea in enumerate(texto.split("\n"), 1):
        linea = re.sub(r"(^|\s)#.*$", "", linea)
        usa = _USES.match(linea)
        if usa:
            valor = usa.group(1).strip("\"'")
            if valor.startswith("./"):
                pass
            elif valor.startswith("docker://"):
                if not re.search(r"@sha256:[0-9a-f]{64}$", valor):
                    problemas.append(f"línea {numero}: uses {valor}: una imagen de docker se fija por su resumen (@sha256:…)")
            elif not re.fullmatch(r".+@[0-9a-fA-F]{40}", valor):
                problemas.append(f"línea {numero}: uses {valor}: tiene que terminar en @ y un commit de 40 caracteres hexadecimales")
        if _TOKENS_ESCRITOS.search(linea):
            problemas.append(f"línea {numero}: lleva un token escrito")
        clave = _CLAVE_DE_SECRETO.match(linea)
        if clave and not _SECRETO_BIEN_DICHO.fullmatch(clave.group(2).strip("\"'")) and not usa:
            problemas.append(f"línea {numero}: {clave.group(1)} lleva un valor escrito; solo vale ${{{{ secrets.NOMBRE }}}} (token)")
    return problemas


def problemas_para_publicar(raiz):
    """La puerta estricta de publicar: A3 a A6 y A15 sobre el `pyproject.toml`, A14 sobre cada flujo y, además, lo que A6 y A14
    dejan pasar mientras faltan datos (campos vacíos, un commit de 40 ceros). Lo corre el propio flujo antes de publicar."""
    raiz, problemas = Path(raiz), []
    ruta = raiz / "pyproject.toml"
    if not ruta.is_file():
        problemas.append("pyproject.toml: no existe")
    else:
        try:
            datos = leer_toml(ruta.read_text(encoding="utf-8"))
        except Exception as e:  # noqa: BLE001 — es la puerta: cualquier fallo al leerlo es un motivo para no publicar, y se dice
            problemas.append(f"pyproject.toml: no se puede leer ({e})")
        else:
            for comprobar in (problemas_de_licencia_del_pyproject, problemas_de_publicacion, problemas_de_dependencias):
                problemas += [f"pyproject.toml: {m}" for m in comprobar(datos)]
            problemas += [f"pyproject.toml: {m}" for m in problemas_del_nombre(_campo(datos, "project", "name"))]
            problemas += [f"pyproject.toml: {m}" for m in problemas_de_version(_campo(datos, "project", "version"))]
    flujos = sorted((raiz / ".github" / "workflows").glob("*.y*ml")) if (raiz / ".github" / "workflows").is_dir() else []
    if not flujos:
        problemas.append(".github/workflows: no hay ningún flujo")
    for flujo in flujos:
        texto = flujo.read_text(encoding="utf-8")
        problemas += [f"{flujo.name}: {m}" for m in problemas_del_flujo(texto)]
        for numero, linea in enumerate(texto.split("\n"), 1):
            if re.search(r"@0{40}\b", re.sub(r"(^|\s)#.*$", "", linea)):
                problemas.append(f"{flujo.name}: línea {numero}: el commit es de 40 ceros, el de relleno; falta el real")
    return problemas


# --- A16: sin enlace de descarga del modelo ---------------------------------------

_ENLACE_DE_DESCARGA = re.compile(r"https?://\S*(?:buffalo_l\.zip|releases/download)\S*", re.IGNORECASE)


def problemas_de_descarga(raiz, rutas):
    """A16: un `ruta:línea: …` por cada línea con un enlace (http o https) al zip de `buffalo_l` o a una descarga de «releases»."""
    raiz, problemas = Path(raiz), []
    for ruta in rutas:
        texto = (raiz / ruta).read_bytes().decode("utf-8", errors="replace")
        for numero, linea in enumerate(texto.split("\n"), 1):
            m = _ENLACE_DE_DESCARGA.search(linea)
            if m:
                problemas.append(f"{ruta}:{numero}: enlace de descarga ({m.group(0)[:80]})")
    return problemas


# --- A17: el README ---------------------------------------------------------------------------------------

EXIGENCIAS_DEL_README = {
    "solo para investigación no comercial": [re.compile(r"solo para investigaci[oó]n no comercial", re.IGNORECASE)],
    "insightface 0.7.3": [re.compile(r"insightface[^\n]{0,40}0\.7\.3", re.IGNORECASE)],
    "onnxruntime 1.22.0": [re.compile(r"onnxruntime[^\n]{0,40}1\.22\.0", re.IGNORECASE)],
    "Límites conocidos": [re.compile(r"^#{1,6}[ \t]*Límites conocidos[ \t]*$", re.MULTILINE)],
    "alcance de la telemetría": [re.compile(r"afecta a todo", re.IGNORECASE)],
    "consulta de albumentations": [re.compile(r"pypi\.org")],
    "huellas propias": [re.compile(r"huellas_propias\.txt")],
}


def problemas_del_readme(texto):
    """A17: lo que falta en el README, un motivo por cada cosa."""
    return [f"el README no dice «{clave}»" for clave, patrones in EXIGENCIAS_DEL_README.items()
            if not all(p.search(texto) for p in patrones)]
