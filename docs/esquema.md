# Pupila · esquema

**Palabras:**

- **Las tres capas:** la de ComfyUI (cajas C) recibe y entrega; el adaptador (cajas A) es el único que toca el
  modelo; el núcleo (cajas N) trabaja solo con números.
- **La huella:** el resumen SHA-256 de un fichero. Si el fichero cambia, su huella también.
- **Una pasada:** cada vez que el detector busca caras en una imagen.
- **Un ojo usable:** el que supera los controles de la vista 3 y entra en las máscaras.

**Colores:** azul, disparador; morado, proceso; amarillo en rombo, decisión; turquesa, resultado; naranja,
fallo u ojo descartado; verde, final; rojo de borde grueso, punto sin vuelta atrás. Un cilindro gris es un
fichero; una elipse, un actor que no controlamos.

## Vista 1 · El recorrido de una ejecución

```mermaid
flowchart TD
    C1["C1 · Disparador<br/>ComfyUI ejecuta el nodo"]:::disparador
    C2["C2 · Separar el lote en imágenes"]:::proceso
    C3["C3 · Comprobar los mandos"]:::proceso
    A1["A1 · Evitar la consulta<br/>de albumentations"]:::proceso
    A2["A2 · Comprobar la huella<br/>de los dos modelos"]:::proceso
    A3["A3 · Apagar la telemetría<br/>de onnxruntime"]:::proceso
    A4{"A4 · ¿Están ya cargados?"}:::decision
    A5["A5 · Cargar los dos modelos"]:::sinvuelta
    A6["A6 · Buscar las caras<br/>y los puntos de sus ojos"]:::proceso
    N1["N1 · Validar lo detectado"]:::proceso
    N2["N2 · Juntar las dos pasadas"]:::proceso
    N3["N3 · Descartar por puntuación"]:::proceso
    N4["N4 · Numerar las caras por tamaño"]:::proceso
    N5["N5 · Dar estado a cada ojo"]:::proceso
    N6["N6 · Nombrar cada ojo"]:::proceso
    N7["N7 · Dibujar las máscaras"]:::proceso
    N8{"N8 · ¿Quedan imágenes?"}:::decision
    N9["N9 · Escribir el informe y los datos"]:::proceso
    C4["C4 · Pasar las máscaras a tensores"]:::proceso
    C5["C5 · Final<br/>las máscaras, listas para un detallador"]:::final

    C1 -->|imagen y mandos| C2
    C2 -->|imágenes| C3
    C3 -->|mandos válidos| A1
    A1 -->|variable puesta| A2
    A2 -->|ficheros aceptados| A3
    A3 -->|telemetría apagada| A4
    A4 -->|no| A5
    A4 -->|sí| A6
    A5 -->|dos sesiones| A6
    A6 -->|caras de una imagen| N1
    N1 -->|caras válidas| N2
    N2 -->|caras sin repetir| N3
    N3 -->|caras con puntuación suficiente| N4
    N4 -->|caras numeradas| N5
    N5 -->|ojos con estado| N6
    N6 -->|ojos con nombre| N7
    N7 -->|máscaras de la imagen| N8
    N8 -->|sí, la siguiente| A6
    N8 -->|no| N9
    N9 -->|máscaras, informe y datos| C4
    C4 -->|las seis salidas| C5

    classDef disparador fill:#a5d8ff,stroke:#4a9eed,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
    classDef final fill:#b2f2bb,stroke:#22c55e,color:#1e1e1e
```

El estado de cada ojo (N5) sigue la vista 3. Lo que falla sale por la vista 4.

| Caja | Lo que el dibujo no dice |
|---|---|
| C3 | Dice todos los mandos que fallan a la vez, y antes de tocar el modelo. |
| A1 | Pone `NO_ALBUMENTATIONS_UPDATE=1` solo en el proceso de ComfyUI, y solo si no estaba definida. |
| A2 | Lee los ficheros enteros en cada ejecución. Valen las huellas anotadas en Pupila y las de `huellas_propias.txt`. |
| A3 | Lo hace una vez, y afecta a todo ComfyUI hasta que se cierra. |
| A4 | Los reutiliza mientras no cambien ni la carpeta ni las huellas. |
| A5 | De los cinco modelos de `buffalo_l` carga dos, y pide la CPU. |
| A6 | La pasada normal mira la imagen a 640 píxeles de lado. Con `busqueda` hace otra a 1280, para ver caras pequeñas. |
| N2 | Si dos recuadros se solapan más de la mitad (IoU mayor de 0,5), son la misma cara: se queda la de más puntuación. |
| N3 | Las que no llegan a `umbral`, pero sí a 0,30, salen en el informe como descartadas. |
| N4 | La cara 1 es la mayor. |
| N6 | Lo nombra por su sitio en la imagen: izquierda o derecha, o arriba o abajo si la cara está tumbada. |
| N7 | `margen` y `suavizado` son fracciones del ancho del ojo. El borde suavizado no pasa de 99 píxeles. |
| C4 | Si ninguna cara tiene un ojo usable, entrega una máscara de ceros: el flujo no se rompe. |

## Vista 2 · Lo que entra y lo que sale

```mermaid
flowchart LR
    ACT1(["Quien usa ComfyUI<br/>elige la imagen y los mandos<br/>y pone los modelos a mano"]):::actor
    LIB(["insightface y onnxruntime<br/>ejecutan los modelos<br/>no los controlamos"]):::actor
    DET(["El detallador<br/>otro nodo, de otro autor<br/>no lo controlamos"]):::actor
    MOD[("LOS DOS MODELOS<br/>det_10g.onnx y 2d106det.onnx")]:::fichero
    HUE[("HUELLAS PROPIAS<br/>huellas_propias.txt, si existe")]:::fichero
    P1["P1 · Capa de ComfyUI<br/>(C2 a C4)"]:::proceso
    P2["P2 · Adaptador<br/>(A1 a A6)"]:::proceso
    P3["P3 · Núcleo<br/>(N1 a N9)"]:::proceso
    MAS["Dos máscaras<br/>por cara y por imagen"]:::resultado
    TEX["Informe, datos<br/>y dos recuentos"]:::resultado

    ACT1 -->|imagen y mandos| P1
    ACT1 -->|a mano| MOD
    ACT1 -.->|si quiere| HUE
    MOD -->|solo lectura| P2
    HUE -->|solo lectura| P2
    P1 -->|imágenes| P2
    P1 -->|mandos| P3
    P2 <-->|sesiones| LIB
    P2 -->|caras y puntos| P3
    P3 -->|máscaras, informe y datos| P1
    P1 --> MAS
    P1 --> TEX
    MAS --> DET

    classDef actor fill:#ffd8a8,stroke:#f59e0b,color:#1e1e1e
    classDef fichero fill:#e9ecef,stroke:#868e96,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef resultado fill:#c3fae8,stroke:#06b6d4,color:#1e1e1e
```

- **Nunca descarga** los modelos ni se conecta a nada. `albumentations`, que `insightface` carga por dentro, sí
  puede consultar pypi.org: A1 lo evita, salvo que otro nodo la haya cargado antes o que la variable ya
  tuviera otro valor.
- **Nunca guarda nada:** el informe y los datos salen por el nodo.
- **El núcleo no sabe qué modelo hay detrás.** De cada cara recibe el recuadro, la puntuación y los puntos de sus
  ojos: para usar otro modelo basta con otro adaptador.

`datos` lleva lo mismo que el informe, en JSON, y dice a qué imagen y a qué cara corresponde cada máscara.

## Vista 3 · El camino de un ojo

```mermaid
flowchart TD
    O1["O1 · Disparador<br/>llega un ojo de una cara numerada"]:::disparador
    O2["O2 · Medir el ojo"]:::proceso
    O3{"O3 · ¿Tiene un contorno válido?"}:::decision
    O4{"O4 · ¿Llega a ojo_minimo?"}:::decision
    O5{"O5 · ¿Mide al menos la mitad<br/>que el otro ojo?"}:::decision
    O6{"O6 · ¿Está dentro de su cara?"}:::decision
    O7{"O7 · ¿Se solapa con el ojo<br/>de otra cara?"}:::decision
    O8{"O8 · ¿Ha pasado por poco?"}:::decision
    O9{"O9 · ¿Se admiten<br/>los ojos dudosos?"}:::decision
    X3["Descartado<br/>contorno inválido"]:::fallo
    X4["Descartado<br/>demasiado pequeño"]:::fallo
    X5["Descartado<br/>contorno aplastado"]:::fallo
    X6["Descartado<br/>fuera de su cara"]:::fallo
    X7["Descartado<br/>solapa con el ojo de la cara N"]:::fallo
    X9["Descartado<br/>dudoso"]:::fallo
    USABLE["Usable<br/>entra en las máscaras · a N6"]:::resultado
    DUDOSO["Usable y dudoso<br/>entra, con su nota · a N6"]:::resultado

    O1 -->|puntos| O2
    O2 -->|contorno, centro y ancho| O3
    O3 -->|sí| O4
    O3 -->|no| X3
    O4 -->|sí| O5
    O4 -->|no| X4
    O5 -->|sí| O6
    O5 -->|no| X5
    O6 -->|sí| O7
    O6 -->|no| X6
    O7 -->|no| O8
    O7 -->|sí| X7
    O8 -->|no| USABLE
    O8 -->|sí| O9
    O9 -->|sí| DUDOSO
    O9 -->|no| X9

    classDef disparador fill:#a5d8ff,stroke:#4a9eed,color:#1e1e1e
    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef resultado fill:#c3fae8,stroke:#06b6d4,color:#1e1e1e
    classDef fallo fill:#ffe8cc,stroke:#f76707,color:#1e1e1e
```

| Caja | Cómo decide |
|---|---|
| O2 | El ancho es el lado mayor del recuadro que encierra los puntos. |
| O3 | No vale si los puntos están alineados, o si los dos ojos de la cara caen en el mismo sitio. |
| O5 | Solo compara si el otro ojo tiene un contorno válido. |
| O6 | Mira si el centro del ojo cae en el recuadro de la cara. |
| O7 | Compara los ojos que han llegado hasta aquí. Con un IoU mayor de 0,5, se queda el de la cara con más puntuación. |
| O8 | Ha pasado por poco si no llega a 1,25 veces `ojo_minimo` o al 65 % del ancho del otro ojo. |
| O9 | Lo dice el mando `ojos_dudosos`. |

**El modelo coloca siempre los dos ojos,** aunque uno esté tapado, y no dice cuánto se fía de cada uno. Por eso
el estado sale solo de la geometría, y un ojo inventado puede pasar por bueno.

**Una cara está «de perfil o girada»** si la distancia entre sus ojos no llega a la cuarta parte de su ancho. Es
una nota del informe: no descarta nada.

## Vista 4 · Las salidas fuera de lo normal

```mermaid
flowchart LR
    C2["C2, C3"]:::proceso -.-> E1["E1 · Imagen o mandos que no valen"]:::fallo
    A2["A2"]:::proceso -.-> E2["E2 · Modelo que falta<br/>o que no se puede leer"]:::fallo
    A2 -.-> E3["E3 · Huella que no coincide"]:::fallo
    A3["A3"]:::proceso -.-> E4["E4 · Telemetría que no se puede apagar"]:::fallo
    A3 -.-> E5["E5 · Falta onnxruntime o insightface"]:::fallo
    A4["A4"]:::decision -.-> E5
    A5["A5"]:::sinvuelta -.-> E6["E6 · Modelo que no se puede usar"]:::fallo
    A6["A6"]:::proceso -.-> E6
    N1["N1"]:::proceso -.-> E7["E7 · Datos inválidos del detector"]:::fallo

    classDef proceso fill:#d0bfff,stroke:#8b5cf6,color:#1e1e1e
    classDef decision fill:#fff3bf,stroke:#f59e0b,color:#1e1e1e
    classDef sinvuelta fill:#ffc9c9,stroke:#c92a2a,stroke-width:4px,color:#1e1e1e
    classDef fallo fill:#ffe8cc,stroke:#f76707,color:#1e1e1e
```

**Todas detienen el nodo,** y ComfyUI enseña el mensaje tal cual. No sale ninguna máscara, tampoco de las
imágenes del lote que ya estuvieran hechas.

| Caja | Lo que el dibujo no dice |
|---|---|
| E2 | Dice qué fichero es y dónde lo busca. |
| E3 | Da la huella esperada y la hallada, y explica cómo anotar una propia. No se carga ninguno de los dos modelos. |
| E4 | Prefiere no cargar el modelo a dejar la telemetría encendida. |
| E5 | No instala nada: dice cuál falta o, si está instalado y no se puede importar, por qué. |
| E6 | `insightface` no lo abre o no lo reconoce, o el modelo de los ojos no da 106 puntos. |
| E7 | Dice en qué imagen, en qué pasada y en qué cara, y por qué. |

**No detienen nada, pero salen en el informe:** una huella propia o un `huellas_propias.txt` que no se puede leer,
una versión de `insightface` u `onnxruntime` que no se ha probado, un modelo que no usa la CPU pedida y una
consulta de `albumentations` que A1 no ha podido evitar.
