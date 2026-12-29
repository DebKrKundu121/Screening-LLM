import os
import urllib.request

import numpy as np
from kokoro_onnx import Kokoro

MODEL_DIRECTORY = "models"
DOWNLOAD_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files/"
MODEL_FILE = "kokoro-v0_19.onnx"
VOICES_FILE = "voices.json"
SAMPLE_RATE = 24_000


def _get_model_file(file_name):
    """Return the path of a voice model file, downloading it the first time."""
    path = os.path.join(MODEL_DIRECTORY, file_name)
    if not os.path.exists(path):
        print(f"Downloading {file_name} (first run only)...")
        os.makedirs(MODEL_DIRECTORY, exist_ok=True)
        # Download under another name, so a broken download is never mistaken for the real file.
        urllib.request.urlretrieve(DOWNLOAD_URL + file_name, path + ".part")
        os.replace(path + ".part", path)
    return path


class LocalTTS:
    """Text-to-speech with the Kokoro model, which runs on this computer."""
    def __init__(self, voice="af_sarah"):
        """
        Load the voice model.

        Args:
            voice (str): The name of the Kokoro voice to use.
        """
        self.voice = voice
        self.model = Kokoro(_get_model_file(MODEL_FILE), _get_model_file(VOICES_FILE))

    def synthesize(self, text, speed=1.0):
        """
        Turn text into speech.

        Args:
            text (str): The text to speak.
            speed (float): Speaking speed, where 1.0 is normal.

        Returns:
            bytes: 16-bit mono audio at SAMPLE_RATE.
        """
        samples, _ = self.model.create(text, voice=self.voice, speed=speed, lang="en-us")
        return (np.clip(samples, -1, 1) * 32767).astype(np.int16).tobytes()
