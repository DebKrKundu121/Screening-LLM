import os

from hume_audio_decisions import DecisionsClient, DecisionsRequest, Question_Score

# What Hume is told about every recording.
CONTEXT = "A job candidate answering one question in a phone screening interview. The candidate is the only speaker."

# The questions Hume answers about how the candidate's voice sounds.
# Keep the same questions in the same order for every candidate, because changing them can change the scores.
QUESTIONS = {
    "confident": "How confident does the candidate sound?",
    "nervous": "How nervous does the candidate sound?",
    "enthusiastic": "How enthusiastic does the candidate sound?",
    "calm": "How calm does the candidate sound?",
    "hesitant": "How hesitant does the candidate sound?",
}
SCALE = ["Not at all", "2", "3", "4", "Extremely"]


class HumeSentimentAnalyzer:
    """Scores how a candidate's voice sounds, using Hume's Audio Decisions API."""
    def __init__(self, api_key=None):
        """
        Initialize the HumeSentimentAnalyzer.

        Args:
            api_key (str): API key for Hume.ai.

        Raises:
            ValueError: If the API key is not provided.
        """
        if not api_key:
            raise ValueError("API key is required")
        self.client = DecisionsClient(api_key=api_key)
        self.request = DecisionsRequest(
            context=CONTEXT,
            questions={name: Question_Score(instructions=question, criteria=SCALE) for name, question in QUESTIONS.items()}
        )

    def analyze_audio(self, file_path):
        """
        Score how the speaker in a recording sounds.

        Args:
            file_path (str): Path to a WAV file between 1 second and 5 minutes long.

        Returns:
            dict: A score for each question, from 0 (not at all) to 1 (extremely).

        Raises:
            FileNotFoundError: If the audio file does not exist.
            Exception: For any other errors during analysis.
        """
        try:
            print(f"Analyzing audio file: {file_path}")
            with open(file_path, "rb") as audio:
                response = self.client.decisions.create(
                    file=(os.path.basename(file_path), audio, "audio/wav"),
                    request=self.request
                )
            # Hume returns the average level, counted from 0. Divide by the highest level to get 0 to 1.
            highest_level = len(SCALE) - 1
            return {name: round(response.answers[name].score / highest_level, 2) for name in QUESTIONS}
        except Exception as e:
            print(f"Error analyzing audio: {str(e)}")
            raise

    def print_analysis(self, analysis):
        """
        Print the analysis results.

        Args:
            analysis (dict): The scores returned by analyze_audio.
        """
        print("Voice Scores:")
        for name, score in analysis.items():
            print(f"  {name}: {score}")


# Example usage, from the project folder:
#   python -m src.utils.humewrapper data/interviews/1725184560/audio/audio_2_1725184560.wav
if __name__ == "__main__":
    import sys
    from src.utils.env import load_api_keys

    load_api_keys()
    analyzer = HumeSentimentAnalyzer(os.getenv("HUME_API_KEY"))
    analyzer.print_analysis(analyzer.analyze_audio(sys.argv[1]))
