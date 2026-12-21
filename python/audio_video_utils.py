"""Funciones de apoyo para leer/escribir audio y extraerlo de videos."""
import numpy as np
import noisereduce as nr

from moviepy import VideoFileClip
from numpy.typing import NDArray
from scipy.io import wavfile
from scipy.signal import resample, welch, spectrogram, butter, sosfiltfilt

def extract_audio_from_mp4(video_path, audio_path):
    """Guarda la pista de audio de un video como .wav (PCM 16 bits)."""
    video = VideoFileClip(str(video_path))
    try:
        if video.audio is None:
            raise ValueError("el video no tiene audio")
        video.audio.write_audiofile(str(audio_path), logger=None)
    finally:
        video.close()

def from_data_to_float32(x: np.ndarray):
    """Convierte muestras enteras/flotantes de un wav a float32 en [-1, 1]."""
    if x.dtype == np.float32:
        return x
    elif x.dtype == np.float64:
        return x.astype(np.float32)
    elif x.dtype == np.int32:
        return x.astype(np.float32) / 2147483648.0
    elif x.dtype == np.int16:
        return x.astype(np.float32) / 32768.0
    elif x.dtype == np.uint8:
        return 2.0 * x.astype(np.float32) / 255.0 - 1.0
    else:
        raise ValueError(f"Tipo de dato no soportado: {x.dtype}")

def get_data_from_wav(path):
    """Lee un wav. Devuelve (fs, data) con data de forma (muestras,) o (muestras, canales)."""
    fs, data = wavfile.read(path)
    return fs, data

def to_wav_file(data: np.ndarray, fs: int, out_path):
    wavfile.write(out_path, fs, data)

def get_channel_with_higher_energy(data: np.ndarray) -> np.ndarray:
    """Devuelve el canal con mayor energía.

    Espera la forma que entrega scipy.io.wavfile: (muestras, canales).
    """
    if data.ndim == 1:
        return data  # ya es mono

    # float64 para que int16**2 no se desborde
    energies = np.sum(data.astype(np.float64) ** 2, axis=0)
    return data[:, int(np.argmax(energies))]


def load_wav_fs_mono(filepath, desired_sample_rate=16_000):
    """Lee un wav y lo devuelve como (16000, forma de onda float32 mono en [-1, 1])."""
    sr, wav = wavfile.read(filepath)
    wav = from_data_to_float32(wav)
    if wav.ndim > 1:  # estéreo -> mono
        wav = wav.mean(axis=1)
    if sr != desired_sample_rate:
        n_samples = int(len(wav) * desired_sample_rate / sr)
        wav = resample(wav, n_samples).astype(np.float32)
    return desired_sample_rate, wav

def ensure_sample_rate(original_sample_rate, waveform, desired_sample_rate=16000):
    """Remuestrea la forma de onda si hace falta."""
    if original_sample_rate != desired_sample_rate:
        desired_length = int(round(float(len(waveform)) / original_sample_rate * desired_sample_rate))
        waveform = resample(waveform, desired_length)
    return desired_sample_rate, waveform

def second_to_srt_time(seconds):
    """Convierte segundos al formato de tiempo SRT (HH:MM:SS,mmm)."""
    ms = int((seconds - int(seconds)) * 1e3)
    total_seconds = int(seconds)

    h = total_seconds // 3600
    m = (total_seconds % 3600) // 60
    s = total_seconds % 60

    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"

# ---------------------------------------------------------------
# DSP: espectros, SNR y denoising
# ---------------------------------------------------------------
def espectro_welch(x: np.ndarray, fs: int, recorte_s: float = 0, nperseg: int = 4096):
    """Nivel (dB) de la densidad espectral de potencia con Welch (mediana).
    recorte_s: segundos que se descartan al inicio y al final."""
    if recorte_s > 0:
        n = int(recorte_s * fs)
        x = x[n:-n]
    f, potencia = welch(x, fs, nperseg=nperseg, average="median")

    # Sacamos f[0] de las frecuencias y el espectro
    return f[1:], 10 * np.log10(potencia[1:])

def espectro_tramos(x: np.ndarray, fs: int, tiempos: np.ndarray | list[tuple[float, float]], margen: float = 0.1, nperseg: int = 4096):
    """mediana del Nivel (dB) espectrograma solo dentro de los tramos (inicio, fin) en segundos."""
    f, t, potencia = spectrogram(x, fs, window="hann", nperseg=nperseg, noverlap=nperseg // 2)
    elegidos = np.zeros(len(t), dtype=bool)
    for inicio, fin in tiempos:
        elegidos |= (t >= inicio + margen) & (t <= fin - margen)
    return f[1:], 10 * np.log10(np.median(potencia[1:, elegidos], axis=1))

def diferencia_bandas(f: np.ndarray, nivel: np.ndarray, referencia: np.ndarray, bandas: list[tuple[float, float]]):
    """Mediana de (nivel - referencia) en dB dentro de cada banda (fl, fh)."""
    resultado = {}
    for fl, fh in bandas:
        banda = (f >= fl) & (f < fh)
        resultado[f"{fl}-{fh} Hz"] = np.median(nivel[banda] - referencia[banda])
    return resultado

def snr_estimado(x: np.ndarray, ruido: np.ndarray, fs: int, banda: tuple[float, float] = (100, 10_000), recorte_s: float = 0):
    """Cuánto suena la fuente sobre el ruido, en dB.
    sobre_fondo: (fuente + ruido) sobre el ruido. snr: solo la fuente sobre el ruido."""
    f, nivel_x = espectro_welch(x, fs, recorte_s)
    f, nivel_ruido = espectro_welch(ruido, fs)
    b = (f >= banda[0]) & (f < banda[1])
    sobre_fondo = np.median(nivel_x[b] - nivel_ruido[b])
    snr = 10 * np.log10(max(10 ** (sobre_fondo / 10) - 1, 1e-3))
    return sobre_fondo, snr

def denoising(x: np.ndarray, ruido_fondo: np.ndarray, fs: int, prop: float = 0.9):
    """Quita el ruido estacionario de x usando ruido_fondo como perfil (noisereduce).
    prop: fracción del ruido que se quita (1.0 = todo)."""
    return nr.reduce_noise(y=x, sr=fs, y_noise=ruido_fondo, stationary=True, prop_decrease=prop)

def pasa_banda(x: np.ndarray, fs: int, banda: tuple[float, float], orden: int = 4):
    sos = butter(orden, banda, btype="bandpass", fs=fs, output="sos")
    return sosfiltfilt(sos, x).astype(np.float32)