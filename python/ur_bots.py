import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
from sklearn.model_selection import GroupShuffleSplit
from pathlib import Path
from config import DATA_DIR
from audio_video_utils import (load_wav_fs_mono, to_wav_file, espectro_welch, espectro_tramos,
                               diferencia_bandas, snr_estimado, denoising) 

SEMILLA = 42

ROBOTS_UR = DATA_DIR / "robots_ur"
DATABASE = DATA_DIR / "robots_ur" / "Universal Robots Database"
FONDOS_DIR = DATABASE / "Fondo Laboratorios"
CLIPS_CSV = ROBOTS_UR / "clips.csv"

FS = 48_000
MICROFONOS = ["earthworks", "dbx"]
BANDAS = [(100, 500), (500, 1_000), (1_000, 4_000), (4_000, 10_000)]
MARGEN = 0.1 # Segundos descartados al inicio y al final de cada tramo
BARRIDO = 2  # Segundos de barrido al inicio y al final de cada toma

# Denoising (usado para quitar el ruido de fondo de los laboratorios)
PROP = 0.9 # Cantidad de denoising a reudcir
UMBRAL_SNR_DB = 6
BANDA_SNR = (100, 10_000)
SALIDA_DENOISING = ROBOTS_UR / f"denoising_nr{PROP}"

# Robots con los que se trabaja 
ROBOTS = {
    "UR3": {"lab": "AIA", "conjuntos": ["rondas", "rutina_60"], "etiqueta": "articulacion",
            "denoising": True, "renombrar": {"ninguna": "reposo"}},
    "UR30": {"lab": "AIA", "conjuntos": ["rutina_polyscope"], "etiqueta": "fase",
             "denoising": False,
             "renombrar": {"izquierda": "ajuste_base", "izquierda_corta": "ajuste",
                           "sube": "girar_hacia_eje", "regresa": "girar_hacia_eje"}},
}

# Fondos por laboratorio y micrófono
FONDOS = {
    "AIA": {
        "earthworks": "Fondo AIA/02-Fondo Earthworkws-261211_1327.wav",
        "dbx": "Fondo AIA/03-Fondo Dbx 2-261211_1330.wav",
    },
    "Colivri": {
        "earthworks": "Fondo Colivri/fondo_2_earthworks.wav",
        "dbx": "Fondo Colivri/fondo_2_dbx.wav",
    },
}

def cargar_clips(robot):
    """Filas de clips.csv de un robot"""

    clips = pd.read_csv(CLIPS_CSV)
    conjuntos = ROBOTS[robot]["conjuntos"]
    return clips[(clips["robot"] == robot) & clips["conjunto"].isin(conjuntos)].copy()

def mic_de(archivo):
    return Path(archivo).stem.replace("audio_", "")

def tramos(etiquetas):
    """Tiempos (inicio, fin) de reposo y de movimiento de una toma."""
    tiempos = etiquetas[["audio_inicio_s", "audio_fin_s"]].to_numpy()
    es_reposo = (etiquetas["fase"] == "reposo").to_numpy()
    return tiempos[es_reposo], tiempos[~es_reposo]

def formato_eje(eje, titulo):
    eje.set_title(titulo)
    eje.set_xlim(50, 20_000)
    eje.set_xlabel("Frecuencia (Hz)")
    eje.set_ylabel("Nivel (dB)")
    eje.grid()
    eje.legend()

def contraste(x: np.ndarray, etiquetas: pd.DataFrame) -> dict[str, float]:
    """Movimiento menos reposo (dB) en cada banda. Vacío si la toma no tiene reposos."""
    reposos, movimientos = tramos(etiquetas)
    if len(reposos) == 0 or len(movimientos) == 0:
        return {}
    f, quieto = espectro_tramos(x, FS, reposos, MARGEN)
    f, moviendo = espectro_tramos(x, FS, movimientos, MARGEN)
    return diferencia_bandas(f, moviendo, quieto, BANDAS)

class RobotUR:
    """Análisis y denoising de un robot. Carga sus clips y los fondos de su laboratorio una sola vez."""
    def __init__(self, robot):
        
        self.robot = robot # Nombre del robot analizado UR3, UR30, UR10
        self.lab = ROBOTS[robot]["lab"] # Nombre del laboratorio donde se ubica el robot AIA para UR3 y UR30 y Colivri para UR10
        self.clips  = cargar_clips(robot) # Carga todos los clips de un robot

        # ruido de fondo de los microfonos
        self.ruidos = {mic: load_wav_fs_mono(FONDOS_DIR / FONDOS[self.lab][mic], FS)[1]
                       for mic in MICROFONOS}

        self.resumen = None

    # ---------- Graficas para analizar ruido de fondo y movimiento y reposo maquinas vs ruido de fondo de los lab ----------
    def comparar_con_fondo(self):
        """Figura 1: espectro promedio de cada conjunto frente al fondo del laboratorio."""
        fig, ejes = plt.subplots(1, len(MICROFONOS), figsize=(13, 5))
        for eje, mic in zip(ejes, MICROFONOS):
            f, nivel_fondo = espectro_welch(self.ruidos[mic], FS)
            eje.semilogx(f, nivel_fondo, color="black", label=f"Fondo {self.lab}")

            for conjunto, grupo in self.clips.groupby("conjunto"):
                niveles = []
                for archivo in grupo["archivo"].unique():
                    if mic_de(archivo) != mic:
                        continue
                    fs, x = load_wav_fs_mono(DATABASE / archivo, FS)
                    f, nivel = espectro_welch(x, FS, BARRIDO)
                    niveles.append(nivel)
                nivel = np.mean(niveles, axis=0)
                eje.semilogx(f, nivel, alpha=0.8, label=f"{self.robot} {conjunto}")
                for banda, d in diferencia_bandas(f, nivel, nivel_fondo, BANDAS).items():
                    print(self.robot, mic, conjunto, banda, f"sobre el fondo {d:+.1f} dB")

            formato_eje(eje, f"{self.robot} - {mic}")
        plt.tight_layout()
        plt.show()

    def comparar_quieto_moviendo(self):
        """Figura 2: quieto y moviéndose frente al fondo. Solo audios que tienen reposos."""
        if not (self.clips["fase"] == "reposo").any():
            print(self.robot, "no tiene reposos: se salta la figura 2")
            return
        fig, ejes = plt.subplots(1, len(MICROFONOS), figsize=(13, 5))
        for eje, mic in zip(ejes, MICROFONOS):
            ruido = self.ruidos[mic]
            f, nivel_fondo = espectro_tramos(ruido, FS, [(0, len(ruido) / FS)], MARGEN)

            quieto, moviendo = [], []
            for archivo, etiquetas in self.clips.groupby("archivo"):
                reposos, movimientos = tramos(etiquetas)
                if mic_de(archivo) != mic or len(reposos) == 0:
                    continue
                fs, x = load_wav_fs_mono(DATABASE / archivo, FS)
                quieto.append(espectro_tramos(x, FS, reposos, MARGEN)[1])
                moviendo.append(espectro_tramos(x, FS, movimientos, MARGEN)[1])
            quieto = np.mean(quieto, axis=0)
            moviendo = np.mean(moviendo, axis=0)

            q = diferencia_bandas(f, quieto, nivel_fondo, BANDAS)
            m = diferencia_bandas(f, moviendo, nivel_fondo, BANDAS)
            for banda in q:
                print(self.robot, mic, banda, f"| quieto {q[banda]:+.1f} dB | moviendo {m[banda]:+.1f} dB")

            eje.semilogx(f, nivel_fondo, color="black", label=f"Fondo {self.lab}")
            eje.semilogx(f, quieto, label=f"{self.robot} quieto")
            eje.semilogx(f, moviendo, label=f"{self.robot} moviendo")
            formato_eje(eje, f"{self.robot} - {mic}")
        plt.tight_layout()
        plt.show()

    def graficar_snr(self):
        """Un punto por audio, por micrófono, con la línea del umbral."""
        mics = list(self.resumen["mic"].unique())
        fig, eje = plt.subplots(figsize=(6, 5))
        for k, mic in enumerate(mics):
            snr = self.resumen.loc[self.resumen["mic"] == mic, "snr_dB"]
            eje.scatter(np.full(len(snr), k), snr, alpha=0.6)
        eje.axhline(UMBRAL_SNR_DB, color="black", linestyle="--", label=f"umbral {UMBRAL_SNR_DB} dB")
        eje.set_xticks(range(len(mics)))
        eje.set_xticklabels(mics)
        eje.set_title(self.robot)
        eje.set_ylabel("SNR estimado (dB)")
        eje.grid(alpha=0.3)
        eje.legend()
        plt.tight_layout()
        plt.show()

    # ---------- Denoising  ----------
    def aplicar_denoising(self, graficar : bool = False):
        """Mide el SNR de cada audio, decide por micrófono si hace falta denoising"""

        # 1 SNR y contraste de cada audio
        filas = []
        for archivo, etiquetas in self.clips.groupby("archivo"):
            mic = mic_de(archivo)
            _, x = load_wav_fs_mono(DATABASE / archivo, FS)

            # obtiene el nivel sobre el ruido de fondo y el snr
            sobre_fondo, snr = snr_estimado(x, self.ruidos[mic], FS, BANDA_SNR, BARRIDO) 
            fila = {"robot": self.robot, "mic": mic, "archivo": archivo, "snr_dB": snr}

            for banda, d in contraste(x, etiquetas).items():
                fila[f"antes {banda}"] = d
            filas.append(fila)
            print(archivo, f"SNR {snr:+.1f} dB")

        self.resumen = pd.DataFrame(filas)

        # 2. Se verifica que la mediana de todos los audios de un microfono este por debajo 
        # de umbral para aplicar denoising
        snr_mic = self.resumen.groupby("mic")["snr_dB"].median()
        self.resumen["denoising"] = self.resumen["mic"].map(snr_mic) < UMBRAL_SNR_DB

        if not ROBOTS[self.robot]["denoising"]:                                       # nueva 200
            self.resumen["denoising"] = False

        if graficar:
            self.graficar_snr()

        # 3. Denoising para los audio que estan por debajo de UMBRAL_SNR_DB
        for i, fila in self.resumen[self.resumen["denoising"]].iterrows():
            _, x = load_wav_fs_mono(DATABASE / fila["archivo"], FS)
            y = denoising(x, self.ruidos[fila["mic"]], FS, PROP)

            # Crear path de salida para denoising de un archivo y convertirlo a .wav
            destino = SALIDA_DENOISING / fila["archivo"]
            destino.parent.mkdir(parents=True, exist_ok=True)
            to_wav_file(y, FS, destino)

            f, antes = espectro_welch(x, FS, BARRIDO)
            f, despues = espectro_welch(y, FS, BARRIDO)
            b = (f >= BANDA_SNR[0]) & (f < BANDA_SNR[1])
            self.resumen.loc[i, "nivel_bajo_dB"] = np.median(despues[b] - antes[b])

            etiquetas = self.clips[self.clips["archivo"] == fila["archivo"]]
            for banda, d in contraste(y, etiquetas).items():
                self.resumen.loc[i, f"despues {banda}"] = d
            print("limpio:", fila["archivo"])
        
        return self.resumen

    def armar_dataset(self):
        """Tabla de entrenamiento, audio a usar y partición por toma."""
        config = ROBOTS[self.robot]
        datos = self.clips.copy()

        # Cambiando etiquetas segun diccionario ROBOTS
        datos["etiqueta"] = datos[config["etiqueta"]].replace(config["renombrar"])

        resumen = pd.read_csv(ROBOTS_UR / "denoising_resumen.csv")
        datos = datos.merge(resumen[["archivo", "denoising"]], on="archivo", how="left")
        datos["denoising"] = datos["denoising"].eq(True) & config["denoising"]
        datos["audio"] = np.where(datos["denoising"],
                                  SALIDA_DENOISING.name + "/" + datos["archivo"],
                                  DATABASE.name + "/" + datos["archivo"])
        
        datos["particion"] = "entrenamiento"
        for conjunto, grupo in datos.groupby("conjunto"):

            # Conjunto de prueba 20% de las tomas para prueba
            gss = GroupShuffleSplit(n_splits=1, test_size=0.2, random_state=SEMILLA)
            resto, prueba = next(gss.split(grupo, groups=grupo["toma"]))

            # Conjunto de entranamiento con 80%, un 25% se saca para validación
            entrenamiento = grupo.iloc[resto]
            gss = GroupShuffleSplit(n_splits = 1, test_size=0.25, random_state=SEMILLA)
            _, validacion = next(gss.split(entrenamiento, groups=entrenamiento["toma"]))

            datos.loc[grupo.index[prueba], "particion"] = "prueba"
            datos.loc[entrenamiento.index[validacion], "particion"] = "validacion"
            print(conjunto, "| validación:", sorted(entrenamiento["toma"].iloc[validacion].unique()),
                  "| prueba:", sorted(grupo["toma"].iloc[prueba].unique()))
        
        print(pd.crosstab(datos["etiqueta"], datos["particion"], margins=True))
        print("clips en dos particiones:", (datos.groupby("clip_id")["particion"].nunique() > 1).sum())
        
        # Guardar dataset de etiquetas del robot
        datos.to_csv(ROBOTS_UR / f"dataset_{self.robot}.csv", index=False)

        return datos

if __name__ == "__main__":
    for robot in ROBOTS:
        ur = RobotUR(robot)
        # ur.comparar_con_fondo()
        # ur.comparar_quieto_moviendo()
        # ur.aplicar_denoising(graficar=True)
        ur.armar_dataset()

# fondo = {}
# ur3 = {}
# for mic, ruta_fondo in FONDOS.items():
#     fs, fondo[mic] = load_wav_fs_mono(ruta_fondo, FS)

#     ur3[mic] = {}
#     for ruta in sorted(UR3_RONDAS.glob(f"ronda_*/audio_{mic}.wav")):
#         fs, audio = load_wav_fs_mono(ruta, fs)
#         ronda = ruta.parent.name
#         ur3[mic][ronda] = audio
#         print(mic, ronda, fs)

# fig, ejes = plt.subplots(1, 2, figsize=(13, 5))

# for eje, mic in zip(ejes, FONDOS):
#     # Nivel de densidad de poder espectral de cada microfono 
#     f, nivel_fondo = espectro_welch(fondo[mic])
    
#     eje.semilogx(f, nivel_fondo, color="black", label="Fondo AIA")

#     for ronda, audio in ur3[mic].items():
#         # Nivel de densidad de poder de cada ronda respecto a cada microfono
#         f, nivel = espectro_welch(audio)
#         eje.semilogx(f, nivel, alpha=0.6, label=ronda)

#         print("\n")
#         for fl, fh in BANDAS:
#             banda = (f >= fl) & (f < fh)
#             diferencia = np.median(nivel[banda] - nivel_fondo[banda])

            
#             print(mic, ronda, f"{fl} -- {fh} Hz : {diferencia:+.1f} dB")

#     eje.set_title(mic)
#     eje.set_xlim(50, 20e3)
#     eje.set_xlabel("Frecuencia (Hz)")
#     eje.set_ylabel("Nivel (dB)")
#     eje.grid()
#     eje.legend()

# plt.tight_layout()
# plt.show()

# fig, ejes = plt.subplots(1, 2, figsize=(13,5))

# for eje, mic in zip(ejes, FONDOS):
#     duracion = len(fondo[mic]) / FS
#     f, nivel_fondo = espectro_tramos(fondo[mic], [(0, duracion)])

#     quieto = []
#     moviendo = []

#     for ronda, audio in ur3[mic].items():
#         tabla = pd.read_csv(UR3_RONDAS / ronda / "etiquetas.csv")
#         tiempos = tabla[["audio_inicio_s", "audio_fin_s"]].to_numpy()
#         es_reposo = (tabla["fase"] == "reposo").to_numpy()

#         f, nivel = espectro_tramos(audio, tiempos[es_reposo])
#         quieto.append(nivel)
#         f, nivel = espectro_tramos(audio, tiempos[~es_reposo])
#         moviendo.append(nivel)

#     quieto = np.mean(quieto, axis=0)        # ya fuera del for ronda
#     moviendo = np.mean(moviendo, axis=0)

#     for fl, fh in BANDAS:
#         banda = (f >= fl) & (f < fh)
#         q = np.median(quieto[banda] - nivel_fondo[banda])
#         m = np.median(moviendo[banda] - nivel_fondo[banda])
#         print(mic, f"{fl:.0f}-{fh:.0f} Hz | quieto {q:+.1f} dB | moviendo {m:+.1f} dB")

#     eje.semilogx(f, nivel_fondo, color="black", label="Fondo AIA")
#     eje.semilogx(f, quieto, label="UR3 quieto")
#     eje.semilogx(f, moviendo, label="UR3 moviendo")
#     eje.set_title(mic)
#     eje.set_xlim(50, 20e3)
#     eje.set_xlabel("Frecuencia (Hz)")
#     eje.set_ylabel("Nivel (dB)")
#     eje.grid()
#     eje.legend()

# plt.tight_layout()
# plt.show()


# # Denoising del ruido
# PROP = 0.9

# def juntar_tramos(x, tramos):
#     pedazos = [x[int((inicio + MARGEN) * FS) : int((fin - MARGEN) * FS)] for inicio, fin in tramos]
#     return np.concatenate(pedazos)

# def tramos_de(ronda):
#     tabla = pd.read_csv(UR3_RONDAS / ronda / "etiquetas.csv")
#     tiempos = tabla[["audio_inicio_s", "audio_fin_s"]].to_numpy()
#     es_reposo = (tabla["fase"] == "reposo").to_numpy()
#     return tiempos[es_reposo], tiempos[~es_reposo]

# for mic in FONDOS:
#     reposos, _ = tramos_de("ronda_1")
#     ruido = juntar_tramos(ur3[mic]["ronda_1"], reposos)   # unos 24 s de reposos

#     for ronda in ["ronda_2", "ronda_3", "ronda_4", "ronda_5"]:
#         x = ur3[mic][ronda]
#         y = nr.reduce_noise(y=x, sr=FS, y_noise=ruido, stationary=True, prop_decrease=PROP)
#         to_wav_file(y, int(FS), DATA_DIR / f"UR3_{ronda}_{mic}_nr{PROP}.wav")

#         reposos, movimientos = tramos_de(ronda)
#         f, q0 = espectro_tramos(x, reposos)
#         f, m0 = espectro_tramos(x, movimientos)
#         f, q1 = espectro_tramos(y, reposos)
#         f, m1 = espectro_tramos(y, movimientos)

#         for fl, fh in BANDAS:
#             b = (f >= fl) & (f < fh)
#             print(mic, ronda, f"{fl:.0f}-{fh:.0f} Hz | ruido bajó {np.median(q1[b] - q0[b]):+.1f} dB"
#                   f" | mov-quieto antes {np.median(m0[b] - q0[b]):+.1f} después {np.median(m1[b] - q1[b]):+.1f}")