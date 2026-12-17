import numpy as np
import matplotlib.pyplot as plt
from config import DATA_DIR
from audio_video_utils import load_wav_fs_mono
from scipy.signal import welch, spectrogram

DATABASE = DATA_DIR / "robots_ur" / "Universal Robots Database"
FONDO_AIA = DATABASE / "Fondo Laboratorios" / "Fondo AIA"
UR3_RONDAS = DATABASE / "UR3" / "rondas"
UR10_RONDAS = DATABASE / "UR10" / "rondas"
UR30 = DATABASE / "UR30" / "rutina_polyscope"

FS = 48e3
BANDAS = [(100, 500), (500, 1e3), (1e3, 4e3), (4e3, 10e3)]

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
