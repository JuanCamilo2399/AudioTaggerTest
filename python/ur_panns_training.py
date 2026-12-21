import numpy as np
import pandas as pd
import torch
from torch.utils.data import Dataset

from audio_video_utils import load_wav_fs_mono, pasa_banda
from ur_bots import ROBOTS_UR, ROBOTS, SEMILLA, MARGEN, mic_de

FS_MODELO = 32_000            # Cnn14 trabja a 32 kHz
GANANCIA_VIBRACION_DB = (-12, 0)

ENTRENAMIENTO = {
    "UR3" : {"ventana_s": 0.8, "vibracion": False},
    "UR30" : {"ventana_s": 0.4, "vibracion": True}
}

#=================== UR30 añadiendo sonido de mancuerna
VIBRACION = (1.1, 1.75)       # Segundos en la etiqueta "regresa" donde suena un disco de gimnasio
BANDA_VIBRACION = (50, 1_600) # banda en Hz donde se ubica el disco
P_VIBRACION     = 0.5         # probabilidad de mezclar la vibración



class DatasetMovimiento(Dataset):

    def __init__(self, robot : str, particion : str, semilla : int = SEMILLA):
        config = ENTRENAMIENTO[robot]

        