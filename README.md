# Nube Ninja

Una webcam local para hacer desaparecer a una persona con cuervos o un tronco. Funciona en Windows y procesa el vídeo en el equipo. No graba vídeo ni usa el micrófono.

## Preparar y abrirlo

Necesitas Windows de 64 bits, Python 3.14 y conexión a internet para instalar las dependencias.

1. Descarga o clona este repositorio.
2. Abre PowerShell en la carpeta y ejecuta `.\Build.ps1`.
3. Cuando termine, abre `dist-v3\NubeNinja\NubeNinja.exe`. Para crear un acceso directo en el escritorio, ejecuta `.\Create-Shortcut.ps1`.

El programa empaquetado funciona sin Python. Mantén juntos todos los archivos de `dist-v3\NubeNinja`. Si ya tienes una compilación anterior abierta, ciérrala antes de iniciar la nueva.

## Probar la cámara

1. Abre **Nube Ninja** desde el escritorio o desde `dist-v3\NubeNinja\NubeNinja.exe`.
2. Deja la cámara quieta y pulsa **Calibrar fondo**. Sal del encuadre durante la cuenta atrás de 5 segundos y los 2 segundos de captura. Vuelve cuando aparezca «Fondo guardado».
3. La guía sobre la cámara muestra el índice y el medio levantados, con el anular y el meñique recogidos. Mantén el gesto alrededor de un segundo hasta completar el indicador. Repítelo para volver.
4. Elige **Cuervos** o **Tronco** en el selector. También puedes usar **Desaparecer / Volver** con el ratón o la barra espaciadora.

**Ver puntos** muestra dónde se detectan las manos. **Enseñar gesto** permite capturar una postura propia de una o dos manos. Pulsa el botón, prepara el gesto durante la cuenta atrás y mantenlo quieto hasta terminar. Se guarda localmente una descripción numérica de la postura, sin imágenes. Si cuesta activarlo, prueba **Flexible** en Tolerancia. La guía y los puntos aparecen solo en la vista previa.

Si falla la calibración automática, pulsa **Captura manual** y sal del plano hasta que termine. En ese modo se guarda el fondo aunque el detector crea ver una persona, así que comprueba que el encuadre esté vacío.

La tecla **B** inicia la calibración cuando la ventana principal tiene el foco. Si la cámara no abre, prueba otro índice y pulsa **Reintentar**. Cierra otras aplicaciones que estén usando la cámara y revisa los permisos de cámara de Windows.

La captura del fondo se conserva solo en memoria. Si mueves la cámara o cambias mucho la iluminación, vuelve a calibrar. La desaparición usa una imagen fija del fondo, por lo que los objetos que se muevan detrás quedarán congelados mientras estés oculto. La calibración rechaza muestras en las que detecta a una persona.

## Discord y Teams

La aplicación aún no instala ni crea una cámara virtual. El botón **Salida limpia** abre una ventana con el vídeo sin controles. Para usarlo en una reunión, instala [OBS Studio](https://obsproject.com/) si lo deseas y añade una fuente **Captura de ventana** que apunte a `Nube Ninja - Salida limpia`. Ajusta la fuente al lienzo, mantén la ventana abierta y sin minimizar, y pulsa **Iniciar cámara virtual** en OBS. En Discord o Teams selecciona **OBS Virtual Camera** como cámara. Una política de empresa puede impedir cámaras virtuales.

Consulta la [guía de cámara virtual de OBS](https://obsproject.com/kb/virtual-camera-guide).

## Código y compilación

`app.py` contiene la interfaz, `engine.py` gestiona la cámara y MediaPipe, y `effects.py` dibuja las animaciones. Los modelos están incluidos en `models/` y proceden de los recursos oficiales de Google MediaPipe.

Para reconstruir en Windows con Python 3.14 de 64 bits, ejecuta `Build.ps1` desde PowerShell. Crea un entorno virtual, instala las dependencias y genera la carpeta `dist-v3\NubeNinja`. Conserva toda esa carpeta junto al ejecutable. `Create-Shortcut.ps1` crea o actualiza el acceso directo del escritorio si ya apunta a esta aplicación.

La prueba sin cámara se ejecuta con `NubeNinja.exe --self-test ruta\resultado.json`. El resultado incluye el estado de los modelos, el gesto sintético y el dibujo de efectos. Los errores de ejecución se guardan en `%LOCALAPPDATA%\NubeNinja\nube-ninja.log`.

Referencias técnicas [MediaPipe Image Segmenter](https://ai.google.dev/edge/mediapipe/solutions/vision/image_segmenter) y [Hand Landmarker](https://ai.google.dev/edge/mediapipe/solutions/vision/hand_landmarker).
