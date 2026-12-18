import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import noisereduce as nr
from config import DATA_DIR
from audio_video_utils import load_wav_fs_mono, to_wav_file
from scipy.signal import welch, spectrogram

DATABASE = DATA_DIR / "robots_ur" / "Universal Robots Database"
FONDO_AIA = DATABASE / "Fondo Laboratorios" / "Fondo AIA"
UR3_RONDAS = DATABASE / "UR3" / "rondas"
UR10_RONDAS = DATABASE / "UR10" / "rondas"
UR30 = DATABASE / "UR30" / "rutina_polyscope"

FS = 48e3
BANDAS = [(100, 500), (500, 1e3), (1e3, 4e3), (4e3, 10e3)]
MARGEN = 0.1 # Segundos descartados al inicio y al final de cada tramo
# Se cargan los fondos del laboratorio AIA grabados con sus respectivos microfonos
FONDOS = {
    "earthworks" : FONDO_AIA / "02-Fondo Earthworkws-261211_1327.wav",
    "dbx" : FONDO_AIA / "03-Fondo Dbx 2-261211_1330.wav"
}

def espectro_welch(x : np.ndarray):
    
    # Los dos primeros y dos últimos segundos del audio son barridos para sincronizar
    burst_time = 2 * FS
    inicio = int(burst_time)
    final  = -inicio
    x = x[inicio : final]

    f, potencia = welch(x, FS, nperseg=4096, average="median")
    db_potencia = 10 * np.log10(potencia[1:])

    return f[1:], db_potencia

def espectro_tramos(x, tramos):
    f, t, potencia = spectrogram(x, FS, window="hann", nperseg=4096, noverlap=2048)

    elegidos = np.zeros(len(t), dtype=bool)
    for inicio, fin in tramos:
        elegidos |= (t >= inicio + MARGEN) & (t <= fin - MARGEN)

    nivel = 10 * np.log10(np.median(potencia[1:, elegidos], axis=1))
    
    return f[1:], nivel
                          
fondo = {}
ur3 = {}
for mic, ruta_fondo in FONDOS.items():
    fs, fondo[mic] = load_wav_fs_mono(ruta_fondo, FS)

    ur3[mic] = {}
    for ruta in sorted(UR3_RONDAS.glob(f"ronda_*/audio_{mic}.wav")):
        fs, audio = load_wav_fs_mono(ruta, fs)
        ronda = ruta.parent.name
        ur3[mic][ronda] = audio
        print(mic, ronda, fs)

fig, ejes = plt.subplots(1, 2, figsize=(13, 5))

for eje, mic in zip(ejes, FONDOS):
    # Nivel de densidad de poder espectral de cada microfono 
    f, nivel_fondo = espectro_welch(fondo[mic])
    
    eje.semilogx(f, nivel_fondo, color="black", label="Fondo AIA")

    for ronda, audio in ur3[mic].items():
        # Nivel de densidad de poder de cada ronda respecto a cada microfono
        f, nivel = espectro_welch(audio)
        eje.semilogx(f, nivel, alpha=0.6, label=ronda)

        print("\n")
        for fl, fh in BANDAS:
            banda = (f >= fl) & (f < fh)
            diferencia = np.median(nivel[banda] - nivel_fondo[banda])

            
            print(mic, ronda, f"{fl} -- {fh} Hz : {diferencia:+.1f} dB")

    eje.set_title(mic)
    eje.set_xlim(50, 20e3)
    eje.set_xlabel("Frecuencia (Hz)")
    eje.set_ylabel("Nivel (dB)")
    eje.grid()
    eje.legend()

plt.tight_layout()
plt.show()

fig, ejes = plt.subplots(1, 2, figsize=(13,5))

for eje, mic in zip(ejes, FONDOS):
    duracion = len(fondo[mic]) / FS
    f, nivel_fondo = espectro_tramos(fondo[mic], [(0, duracion)])

    quieto = []
    moviendo = []

    for ronda, audio in ur3[mic].items():
        tabla = pd.read_csv(UR3_RONDAS / ronda / "etiquetas.csv")
        tiempos = tabla[["audio_inicio_s", "audio_fin_s"]].to_numpy()
        es_reposo = (tabla["fase"] == "reposo").to_numpy()

        f, nivel = espectro_tramos(audio, tiempos[es_reposo])
        quieto.append(nivel)
        f, nivel = espectro_tramos(audio, tiempos[~es_reposo])
        moviendo.append(nivel)

    quieto = np.mean(quieto, axis=0)        # ya fuera del for ronda
    moviendo = np.mean(moviendo, axis=0)

    for fl, fh in BANDAS:
        banda = (f >= fl) & (f < fh)
        q = np.median(quieto[banda] - nivel_fondo[banda])
        m = np.median(moviendo[banda] - nivel_fondo[banda])
        print(mic, f"{fl:.0f}-{fh:.0f} Hz | quieto {q:+.1f} dB | moviendo {m:+.1f} dB")

    eje.semilogx(f, nivel_fondo, color="black", label="Fondo AIA")
    eje.semilogx(f, quieto, label="UR3 quieto")
    eje.semilogx(f, moviendo, label="UR3 moviendo")
    eje.set_title(mic)
    eje.set_xlim(50, 20e3)
    eje.set_xlabel("Frecuencia (Hz)")
    eje.set_ylabel("Nivel (dB)")
    eje.grid()
    eje.legend()

plt.tight_layout()
plt.show()


# Denoising del ruido
PROP = 0.9

def juntar_tramos(x, tramos):
    pedazos = [x[int((inicio + MARGEN) * FS) : int((fin - MARGEN) * FS)] for inicio, fin in tramos]
    return np.concatenate(pedazos)

def tramos_de(ronda):
    tabla = pd.read_csv(UR3_RONDAS / ronda / "etiquetas.csv")
    tiempos = tabla[["audio_inicio_s", "audio_fin_s"]].to_numpy()
    es_reposo = (tabla["fase"] == "reposo").to_numpy()
    return tiempos[es_reposo], tiempos[~es_reposo]

for mic in FONDOS:
    reposos, _ = tramos_de("ronda_1")
    ruido = juntar_tramos(ur3[mic]["ronda_1"], reposos)   # unos 24 s de reposos

    for ronda in ["ronda_2", "ronda_3", "ronda_4", "ronda_5"]:
        x = ur3[mic][ronda]
        y = nr.reduce_noise(y=x, sr=FS, y_noise=ruido, stationary=True, prop_decrease=PROP)
        to_wav_file(y, int(FS), DATA_DIR / f"UR3_{ronda}_{mic}_nr{PROP}.wav")

        reposos, movimientos = tramos_de(ronda)
        f, q0 = espectro_tramos(x, reposos)
        f, m0 = espectro_tramos(x, movimientos)
        f, q1 = espectro_tramos(y, reposos)
        f, m1 = espectro_tramos(y, movimientos)

        for fl, fh in BANDAS:
            b = (f >= fl) & (f < fh)
            print(mic, ronda, f"{fl:.0f}-{fh:.0f} Hz | ruido bajó {np.median(q1[b] - q0[b]):+.1f} dB"
                  f" | mov-quieto antes {np.median(m0[b] - q0[b]):+.1f} después {np.median(m1[b] - q1[b]):+.1f}")