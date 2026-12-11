# Recortador de video local

Aplicación de escritorio ligera en Python y Tkinter para seleccionar un archivo de video local, definir uno o varios fragmentos por tiempo y unirlos en un único archivo .mp4.

## Descarga directa (Windows)

Si no tienes Python instalado, descarga el ejecutable desde la sección Releases de este repositorio:

1. Ve a Releases y descarga RecortadorVideoLocal.exe.
2. Haz doble clic en el .exe para abrir la aplicación (no requiere instalación de Python ni de FFmpeg por separado).

> Reemplaza TU_USUARIO/TU_REPO en los enlaces de este README por la ruta real de tu repositorio.

## Cómo usar la aplicación

1. Archivo de video local: selecciona el video desde tu equipo usando Examinar... o escribe su ruta.
2. Fragmentos a conservar: ingresa Inicio y Fin en formato SS, MM:SS o HH:MM:SS (por ejemplo, 00:15 a 00:45 o 01:02:10 a 01:03:00) y pulsa Agregar (o Enter). Puedes quitar elementos seleccionados o limpiar toda la lista.
3. Archivo de salida: elige dónde guardar el video resultante (por defecto video_recortado_final.mp4 en tu carpeta de usuario).
4. Recortar y unir: haz clic en el botón y espera a que termine el procesamiento.

## Ejecutar o compilar desde el código fuente

### 1. Instalar dependencias

bash
pip install moviepy imageio-ffmpeg pyinstaller


### 2. Ejecutar el script

bash
python recortador_video.py


### 3. Generar el .exe con PyInstaller

bash
pyinstaller --onefile --noconsole --collect-all imageio_ffmpeg --copy-metadata imageio --copy-metadata moviepy --copy-metadata imageio_ffmpeg --name "RecortadorVideoLocal" recortador_video.py


El ejecutable quedará en dist\RecortadorVideoLocal.exe.

## Aviso de uso

Usa esta herramienta únicamente para uso personal o con contenido sobre el que tengas derechos o autorización. El usuario es responsable del uso que haga de la aplicación.
