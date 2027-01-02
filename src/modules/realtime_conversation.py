import sounddevice as sd
import numpy as np
import scipy.io.wavfile as wav
from joblib import load, dump
from ..utils.anthropicwrapper import CLAUDE_MODEL, ClaudeChatCV
from ..utils.env import load_api_keys
from ..utils.local_stt import LocalSTT
from ..utils.local_tts import LocalTTS, SAMPLE_RATE
import json
import os
import queue
import tkinter as tk
from threading import Thread
import time
import re
from fpdf import FPDF
from .job_details import describe_job
from .job_window import JobWindow

def prepare_window(root):
    """
    Keep a window readable on a Mac, and return the text color for its buttons.

    The windows have fixed light backgrounds, so in Dark Mode the Mac's white text would not show.
    Mac buttons also ignore their background color, so white button text would not show either.
    """
    if root.tk.call("tk", "windowingsystem") != "aqua":
        return "white"
    root.wm_attributes("-appearance", "aqua")  # "aqua" is the Mac's light look
    return "black"


class InterviewBot:
    """
    Manages an AI-driven interview process, handling speech recognition,
    text-to-speech, and conversation flow.
    """
    def __init__(self):
        """Initialize the InterviewBot with default settings and models."""
        load_api_keys()

        # Settings
        self.FS = 44100
        self.THRESHOLD = 50
        self.SILENCE_DURATION = 1.5
        self.CHUNK_SIZE = 1024
        self.SPEAKING_SPEED = 1.1
        self.PASS_PERCENTAGE = 47

        # Globals
        self.pause_loop = True
        self.end_loop = False
        self.unixtime = str(time.time())[:10]
        self.human_audio_n = 0

        self.setup_directories()
        self.ui_updates = queue.Queue()  # window changes requested by the interview thread
        self.interview_error = None
        self.setup_models()

    def setup_directories(self):
        """Create necessary directories for storing interview data."""
        if not os.path.exists(f"data/interviews/{self.unixtime}"):
            os.makedirs(f"data/interviews/{self.unixtime}")
            os.makedirs(f"data/interviews/{self.unixtime}/audio")
            os.makedirs(f"data/interviews/{self.unixtime}/pdfs")
            os.makedirs(f"data/interviews/{self.unixtime}/joblib")
            os.makedirs(f"data/interviews/{self.unixtime}/outcome")
        self.audio_directory = f"data/interviews/{self.unixtime}/audio/"
        self.pdf_directory = f"data/interviews/{self.unixtime}/pdfs/"
        self.joblib_directory = f"data/interviews/{self.unixtime}/joblib/"

    def setup_models(self):
        """Initialize AI models and prompts for the interview process."""
        # Show the job window and wait here until it closes. macOS only allows windows on the main thread.
        self.create_ui_1()
        job_role = self.job["role"]

        self.system_prompt = f"""
        You are a skilled interviewer who is conducting an initial phone screening interview for a candidate for the {job_role} role to see if the candidate
        is at minimum somewhat qualified for the role and worth the time to be fully interviewed. Base your questions on the job details at the end of these instructions,
        and above all on the must-have skills.
        Your job is to begin a friendly discussion with the candidate, and ask questions relevant to the {job_role} role, which may or may not be based on the interviewee's CV,
        which you have access to. Be sure to stick to this topic even if the candidate tries to steer the conversation elsewhere. If the candidate has other experience on his CV, you
        can ask about it, but keep it within the context of the {job_role} role.
        After the candidate responds to each of your questions, you should not summarise or provide feedback on their responses.
        THIS POINT IS KEY! You should not summarise or provide feedback on their responses. You must keep your responses short and concise without reiterating what is good about 
        the candidate's response or experience when they reply.
        You can ask follow-up questions if you wish.
        Once you have asked sufficient questions such that you deem the candidate is or isn't fitting for the role, end the interview by thanking the candidate for their time and 
        informing them that they will receive word soon on the outcome of the screening interview. If the candidate does not seem fititng for the role, or if something feels off 
        such as the candidate being unconfident or very very vague feel free to end the interview early. There is no need to inform them of your opinion of their performance, as 
        this will be evaluated later.
        The candidate will begin the interview by greeting you. You are to greet them back, and begin the interview.
        For this specific run, keep the interview to a maximum of 3 questions. Please end the interview with the phrase 'Thank you for your time'.

        The job details:
        {describe_job(self.job)}
        """
        try:
            cv_path = next((f for f in os.listdir("data/cvs") if "active" in f), None)
            if cv_path is None:
                raise FileNotFoundError("No active CV file found in the 'data/cvs' directory.")
            cv_path = os.path.join("data/cvs", cv_path)
            print(f"cv_path = {cv_path}")
            self.chat_model = ClaudeChatCV(CLAUDE_MODEL, self.system_prompt, cv_path)
            self.chat_model.set_effort("low")  # keeps the pause before each question short
            self.stt_model = LocalSTT()
            self.tts_model = LocalTTS()
        except Exception as e:
            print(f"Error setting up models: {str(e)}")
            raise

    def stream_tts(self, input_string):
        """Stream text-to-speech audio output.
        
        Args:
            input_string (str): The text to be converted to speech."""
        try:
            audio = np.frombuffer(self.tts_model.synthesize(input_string, self.SPEAKING_SPEED), dtype=np.int16)
            sd.play(audio, SAMPLE_RATE, blocking=True)
        except Exception as e:
            print(f"Error in TTS streaming: {str(e)}")

    def record_speech(self):
        """Record audio input from the user.
        
        Returns:
            str: The filename of the recorded audio."""
        print("Recording... Speak now!")
        audio_data = np.array([], dtype=np.int16)
        try:
            with sd.InputStream(samplerate=self.FS, channels=1, dtype='int16') as stream:
                while True:
                    chunk, overflowed = stream.read(self.CHUNK_SIZE)
                    if overflowed:
                        print("Warning: Input overflowed!")
                    audio_data = np.append(audio_data, chunk)

                    if self.pause_loop or self.end_loop:
                        break
            
            self.human_audio_n += 1
            wavstring = f"/audio_{self.human_audio_n}_{self.unixtime}.wav"
            wav.write(self.audio_directory + wavstring, self.FS, audio_data)

            return wavstring
        except Exception as e:
            print(f"Error recording speec: {str(e)}")
            return None
    
    def create_ui_1(self):
        """Show the window where the job advert is pasted and checked, and keep the confirmed job."""
        root = tk.Tk()
        self.job = JobWindow(root, prepare_window(root)).run()
        if self.job is None:
            raise RuntimeError("The job window was closed before the job was confirmed.")

    def create_ui_2(self):
        """Create the second UI for controlling the interview process."""
        def toggle_pause():
            self.pause_button.config(text="Stop" if self.pause_loop else "Speak",
                                bg="red" if self.pause_loop else "green")
            self.pause_loop = not self.pause_loop

        def end_program():
            self.end_loop = True
            root.quit()

        root = tk.Tk()
        root.title("Control Panel")
        button_text = prepare_window(root)
        root.geometry("300x200")
        root.configure(bg='#f0f0f0')

        frame = tk.Frame(root, bg='#f0f0f0')
        frame.pack(expand=True, fill='both', padx=20, pady=20)

        self.pause_button = tk.Button(frame, text="Speak", command=toggle_pause, 
                                bg="green", fg=button_text, font=("Arial", 12), 
                                width=10, height=2)
        self.pause_button.pack(pady=10)

        end_button = tk.Button(frame, text="End Program", command=end_program, 
                            bg="gray", fg=button_text, font=("Arial", 12), 
                            width=10, height=2)
        end_button.pack(pady=10)

        root.protocol("WM_DELETE_WINDOW", end_program)
        
        def apply_ui_updates():
            # Only this thread may touch the window, so it makes the changes the interview thread asks for.
            while not self.ui_updates.empty():
                self.ui_updates.get()()
            root.after(100, apply_ui_updates)

        self.root = root
        apply_ui_updates()
        root.mainloop()
        root.destroy()

    def run_interview(self):
        """Show the control panel while the interview runs on its own thread."""
        self.pause_loop = True
        interview_thread = Thread(target=self.interview_loop)
        interview_thread.start()
        self.create_ui_2()
        interview_thread.join()

        if self.interview_error is not None:
            raise self.interview_error

    def interview_loop(self):
        """Record each answer, send it to Claude and speak the reply, until the interview ends."""
        while not self.end_loop:
            if not self.pause_loop:
                try:
                    time.sleep(0.1)
                    print("Recording speech...")
                    wav_file = self.record_speech()

                    if self.end_loop:
                        break

                    print("Converting speech to text...")
                    self.ui_updates.put(lambda: self.pause_button.config(state="disabled"))
                    text = self.stt_model.transcribe(self.audio_directory + wav_file)
                    print("You said: ", text)

                    if self.end_loop:
                        break
                    print("Chatting...")
                    response = self.chat_model.chat_with_history_doc(text)

                    print("Chatbot: ", response)

                    print("Converting text to speech...")
                    
                    self.stream_tts(response)
                    self.ui_updates.put(lambda: self.pause_button.config(state="normal"))
                    # Check if the response contains the exit phrase
                    if "Thank you for your time" in response:
                        print("Interview ending...")
                        self.ui_updates.put(lambda: self.pause_button.config(state="disabled"))
                        time.sleep(5)
                        self.end_loop = True
                        self.ui_updates.put(self.root.quit)
                        break  # Exit the interview loop
                except Exception as e:
                    print(f"Error in interview loop : {str(e)}")
                    self.interview_error = e  # run_interview raises it again on the main thread
                    self.end_loop = True
                    self.ui_updates.put(self.root.quit)

            else:
                time.sleep(0.1)

    def save_conversation(self):
        """Save the interview conversation to a file and generate a PDF report."""
        try:
            conversation = self.chat_model.get_message_history()
            dump(conversation, self.joblib_directory + "conversation.joblib")
            print(conversation)
        except Exception as e:
            print(f"Error saving joblib file: {str(e)}")
            raise
        # The final decision needs the job too, so keep the one this interview used.
        with open(f"data/interviews/{self.unixtime}/job.json", "w", encoding="utf-8") as file:
            json.dump(self.job, file, indent=4, ensure_ascii=False)
        try:    
            pdf = FPDF()
            pdf.add_page()
            pdf.set_margins(left=10, top=20, right=10)
            pdf.set_font("Helvetica", size=12)
            usable_width = pdf.w - pdf.l_margin - pdf.r_margin - 0

            for turn in conversation[2:]:
                if turn['role'] and turn['content']:
                    pdf.set_font("Helvetica", style="B", size=14)
                    pdf.cell(0, 10, txt=f"{turn['role'].capitalize()}:", ln=True)
                    pdf.set_font("Helvetica", size=12)
                    pdf.x = pdf.l_margin
                    pdf.multi_cell(usable_width, 6, txt=turn['content'])
                    pdf.ln(3)

            pdf.output(self.pdf_directory + "conversation.pdf")
        except Exception as e:
            print(f"Error saving conversation: {str(e)}")
            

    def main(self):
        """Main entry point for running the interview process.
        
        Returns:
            str: The Unix timestamp of the interview session."""
        self.run_interview()
        self.save_conversation()
        return self.unixtime, self.PASS_PERCENTAGE