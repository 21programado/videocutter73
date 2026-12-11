import os
import sys
import queue
import tempfile
import threading
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

# En un .exe "sin consola" stdout/stderr valen None y algunas librerías fallan al escribir.
class _Nulo:
    def write(self, *a, **k):
        pass

    def flush(self, *a, **k):
        pass

    def isatty(self):
        return False


if sys.stdout is None:
    sys.stdout = _Nulo()
if sys.stderr is None:
    sys.stderr = _Nulo()

from moviepy import VideoFileClip, concatenate_videoclips

AVISO = (
    "AVISO: usa esta herramienta únicamente para uso personal. Recortar o "
    "redistribuir videos que no son de tu propiedad puede infringir derechos de autor y "
    "los términos de servicio de las plataformas. Eres responsable del uso que le des."
)


def parsear_tiempo(texto):
    """Convierte 'SS', 'MM:SS' o 'HH:MM:SS' a segundos. Lanza ValueError si es inválido."""
    partes = texto.strip().split(":")
    if not 1 <= len(partes) <= 3:
        raise ValueError(f"Tiempo inválido: '{texto}'")
    try:
        nums = [float(p) for p in partes]
    except ValueError:
        raise ValueError(f"Tiempo inválido: '{texto}'")
    if any(n < 0 for n in nums):
        raise ValueError(f"Tiempo inválido: '{texto}'")
    segundos = 0.0
    for n in nums:
        segundos = segundos * 60 + n
    return segundos


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Recortador de video local")
        self.geometry("680x670")
        self.minsize(640, 630)

        self.cola = queue.Queue()
        self.rangos = []  # lista de (texto_inicio, texto_fin)
        self.trabajando = False

        self._construir_ui()
        self.after(100, self._procesar_cola)
        self.after(300, self._mostrar_aviso_inicial)

    # ---------------- Interfaz ----------------
    def _construir_ui(self):
        pad = {"padx": 10, "pady": 5}

        # Origen local
        marco_origen = ttk.LabelFrame(self, text="1. Archivo de video local")
        marco_origen.pack(fill="x", **pad)

        fila_origen = ttk.Frame(marco_origen)
        fila_origen.pack(fill="x", padx=8, pady=8)
        self.var_origen = tk.StringVar()
        self.entry_origen = ttk.Entry(fila_origen, textvariable=self.var_origen)
        self.entry_origen.pack(side="left", fill="x", expand=True)
        self.btn_examinar = ttk.Button(fila_origen, text="Examinar...", command=self._examinar)
        self.btn_examinar.pack(side="left", padx=(6, 0))

        # Fragmentos
        marco_rangos = ttk.LabelFrame(self, text="2. Fragmentos a conservar (formato SS, MM:SS u HH:MM:SS)")
        marco_rangos.pack(fill="both", expand=True, **pad)

        fila_add = ttk.Frame(marco_rangos)
        fila_add.pack(fill="x", padx=8, pady=6)
        ttk.Label(fila_add, text="Inicio:").pack(side="left")
        self.var_ini = tk.StringVar()
        e_ini = ttk.Entry(fila_add, textvariable=self.var_ini, width=10)
        e_ini.pack(side="left", padx=(4, 12))
        ttk.Label(fila_add, text="Fin:").pack(side="left")
        self.var_fin = tk.StringVar()
        e_fin = ttk.Entry(fila_add, textvariable=self.var_fin, width=10)
        e_fin.pack(side="left", padx=(4, 12))
        e_fin.bind("<Return>", lambda e: self._agregar_rango())
        ttk.Button(fila_add, text="Agregar", command=self._agregar_rango).pack(side="left")

        fila_lista = ttk.Frame(marco_rangos)
        fila_lista.pack(fill="both", expand=True, padx=8, pady=(0, 4))
        self.lista = tk.Listbox(fila_lista, height=6, activestyle="none")
        self.lista.pack(side="left", fill="both", expand=True)
        sb = ttk.Scrollbar(fila_lista, orient="vertical", command=self.lista.yview)
        sb.pack(side="left", fill="y")
        self.lista.config(yscrollcommand=sb.set)

        fila_botones = ttk.Frame(marco_rangos)
        fila_botones.pack(fill="x", padx=8, pady=(0, 8))
        ttk.Button(fila_botones, text="Quitar seleccionado", command=self._quitar_rango).pack(side="left")
        ttk.Button(fila_botones, text="Quitar todos", command=self._limpiar_rangos).pack(side="left", padx=6)

        # Salida
        marco_salida = ttk.LabelFrame(self, text="3. Archivo de salida")
        marco_salida.pack(fill="x", **pad)
        fila_salida = ttk.Frame(marco_salida)
        fila_salida.pack(fill="x", padx=8, pady=8)
        self.var_salida = tk.StringVar(value=os.path.join(os.path.expanduser("~"), "video_recortado_final.mp4"))
        ttk.Entry(fila_salida, textvariable=self.var_salida).pack(side="left", fill="x", expand=True)
        ttk.Button(fila_salida, text="Guardar como...", command=self._elegir_salida).pack(side="left", padx=(6, 0))

        # Acción y progreso
        self.btn_procesar = ttk.Button(self, text="Recortar y unir", command=self._iniciar)
        self.btn_procesar.pack(pady=(8, 4))

        self.barra = ttk.Progressbar(self, mode="determinate", maximum=100)
        self.barra.pack(fill="x", padx=10)
        self.var_estado = tk.StringVar(value="Listo.")
        ttk.Label(self, textvariable=self.var_estado).pack(anchor="w", padx=10, pady=(2, 6))

        # Aviso permanente
        aviso = tk.Label(
            self,
            text=AVISO,
            wraplength=640,
            justify="left",
            bg="#fff4d6",
            fg="#6b4e00",
            relief="solid",
            bd=1,
            padx=8,
            pady=6,
        )
        aviso.pack(fill="x", padx=10, pady=(0, 10))

    def _mostrar_aviso_inicial(self):
        messagebox.showwarning("Uso responsable", AVISO)

    # ---------------- Eventos de UI ----------------
    def _examinar(self):
        ruta = filedialog.askopenfilename(
            title="Selecciona un video",
            filetypes=[
                ("Videos", "*.mp4 *.mkv *.avi *.mov *.webm *.flv *.wmv *.m4v"),
                ("Todos los archivos", "*.*"),
            ],
        )
        if ruta:
            self.var_origen.set(ruta)

    def _elegir_salida(self):
        ruta = filedialog.asksaveasfilename(
            title="Guardar video como",
            defaultextension=".mp4",
            filetypes=[("MP4", "*.mp4")],
            initialfile="video_recortado_final.mp4",
        )
        if ruta:
            self.var_salida.set(ruta)

    def _agregar_rango(self):
        ini, fin = self.var_ini.get().strip(), self.var_fin.get().strip()
        try:
            s_ini, s_fin = parsear_tiempo(ini), parsear_tiempo(fin)
        except ValueError as e:
            messagebox.showerror("Dato inválido", str(e))
            return
        if s_fin <= s_ini:
            messagebox.showerror("Dato inválido", "El fin debe ser mayor que el inicio.")
            return
        self.rangos.append((ini, fin))
        self.lista.insert("end", f"{ini}  →  {fin}")
        self.var_ini.set("")
        self.var_fin.set("")

    def _quitar_rango(self):
        sel = self.lista.curselection()
        if sel:
            self.lista.delete(sel[0])
            del self.rangos[sel[0]]

    def _limpiar_rangos(self):
        self.lista.delete(0, "end")
        self.rangos.clear()

    # ---------------- Proceso ----------------
    def _iniciar(self):
        if self.trabajando:
            return
        origen = self.var_origen.get().strip()
        salida = self.var_salida.get().strip()

        if not origen:
            messagebox.showerror("Falta el archivo", "Selecciona un archivo de video local.")
            return
        if not os.path.isfile(origen):
            messagebox.showerror("Archivo no encontrado", f"No se encontró:\n{origen}")
            return
        if not self.rangos:
            messagebox.showerror("Sin fragmentos", "Agrega al menos un fragmento.")
            return
        if not salida:
            messagebox.showerror("Falta la salida", "Indica dónde guardar el resultado.")
            return

        self.trabajando = True
        self.btn_procesar.config(state="disabled")
        self.barra.config(mode="determinate", value=0)
        rangos = list(self.rangos)
        hilo = threading.Thread(target=self._trabajo, args=(origen, rangos, salida), daemon=True)
        hilo.start()

    def _trabajo(self, ruta_video, rangos, salida):
        video = None
        clips = []
        final = None
        temp_audio = os.path.join(tempfile.gettempdir(), f"temp-audio-recortador-{os.getpid()}.m4a")
        try:
            self.cola.put(("estado", "Recortando fragmentos..."))
            self.cola.put(("indeterminado", True))
            video = VideoFileClip(ruta_video)
            duracion = video.duration

            for ini, fin in rangos:
                s_ini, s_fin = parsear_tiempo(ini), parsear_tiempo(fin)
                if s_ini >= duracion:
                    raise ValueError(f"El inicio {ini} supera la duración del video.")
                s_fin = min(s_fin, duracion)
                clips.append(video.subclipped(s_ini, s_fin))

            self.cola.put(("estado", "Uniendo y exportando (puede tardar)..."))
            final = concatenate_videoclips(clips)
            final.write_videofile(
                salida,
                codec="libx264",
                audio_codec="aac",
                preset="fast",
                temp_audiofile=temp_audio,
                remove_temp=True,
                logger=None,
            )

            self.cola.put(("fin", f"¡Listo! Video guardado en:\n{salida}"))
        except Exception as e:
            self.cola.put(("error", f"{type(e).__name__}: {e}"))
        finally:
            for obj in [final, *clips, video]:
                try:
                    if obj is not None:
                        obj.close()
                except Exception:
                    pass
            if os.path.exists(temp_audio):
                try:
                    os.remove(temp_audio)
                except Exception:
                    pass

    # ---------------- Comunicación hilo -> UI ----------------
    def _procesar_cola(self):
        try:
            while True:
                tipo, dato = self.cola.get_nowait()
                if tipo == "estado":
                    self.var_estado.set(dato)
                elif tipo == "progreso":
                    self.barra.config(mode="determinate")
                    self.barra["value"] = dato
                elif tipo == "indeterminado":
                    self.barra.config(mode="indeterminate")
                    self.barra.start(12)
                elif tipo == "fin":
                    self._terminar()
                    self.var_estado.set("Listo.")
                    messagebox.showinfo("Proceso completado", dato)
                elif tipo == "error":
                    self._terminar()
                    self.var_estado.set("Ocurrió un error.")
                    messagebox.showerror("Error", dato)
        except queue.Empty:
            pass
        self.after(100, self._procesar_cola)

    def _terminar(self):
        self.barra.stop()
        self.barra.config(mode="determinate", value=0)
        self.btn_procesar.config(state="normal")
        self.trabajando = False


if __name__ == "__main__":
    app = App()
    app.mainloop()