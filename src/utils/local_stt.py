import numpy as np
import scipy.io.wavfile as wav
import torch
import whisper
from scipy.signal import resample_poly


def pick_device():
    """Return the fastest processor PyTorch can use: an NVIDIA card, a Mac's graphics chip, or the main processor."""
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    return "cpu"


class LocalSTT:
    """Speech-to-text with the Whisper model, which runs on this computer."""
    def __init__(self, model_name="medium"):
        """
        Load the speech model, downloading it the first time.

        Args:
            model_name (str): The Whisper model size to use.
        """
        self.device = pick_device()
        print(f"Loading Whisper on: {self.device}")
        self.model = whisper.load_model(model_name, device=self.device)

    def transcribe(self, file_path):
        """
        Turn a recording into text.

        Args:
            file_path (str): Path to a 16-bit mono WAV file.

        Returns:
            str: What was said.
        """
        # Whisper needs 16,000 samples per second. Given a file name it would call the separate
        # ffmpeg program to convert it, so convert here instead and ffmpeg is not needed.
        sample_rate, samples = wav.read(file_path)
        samples = samples.astype(np.float32) / 32768
        samples = resample_poly(samples, whisper.audio.SAMPLE_RATE, sample_rate).astype(np.float32)
        # Half-precision numbers (fp16) are only used on NVIDIA cards.
        return self.model.transcribe(samples, language="en", fp16=self.device == "cuda")["text"]
