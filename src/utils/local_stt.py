import shutil

import torch
import whisper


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

        Raises:
            RuntimeError: If ffmpeg is not installed.
        """
        # Whisper starts the separate ffmpeg program to open each recording. Without it, Whisper's own
        # error only appears after the first answer and looks as if the recording is missing.
        if shutil.which("ffmpeg") is None:
            raise RuntimeError(
                "ffmpeg is not installed. On a Mac, run: brew install ffmpeg. "
                "On Windows, run: winget install --id=Gyan.FFmpeg -e, then open a new terminal."
            )

        self.device = pick_device()
        print(f"Loading Whisper on: {self.device}")
        self.model = whisper.load_model(model_name, device=self.device)

    def transcribe(self, file_path):
        """
        Turn a recording into text.

        Args:
            file_path (str): Path to the recording.

        Returns:
            str: What was said.
        """
        # Half-precision numbers (fp16) are only used on NVIDIA cards.
        return self.model.transcribe(file_path, language="en", fp16=self.device == "cuda")["text"]
