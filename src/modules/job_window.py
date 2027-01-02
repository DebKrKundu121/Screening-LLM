"""The first window: paste a job advert, then check and confirm what Claude found in it."""
import queue
import tkinter as tk
from threading import Thread

from .job_details import JobForm, Flag, extract_job_form, find_flags

BACKGROUND = "#f0f0f0"


class JobWindow:
    """
    Shows two screens in one window: the paste box, then the form to check.

    After run() returns, `job` holds the confirmed form and the advert, or None if the window was closed.
    """
    def __init__(self, root, button_text):
        """
        Args:
            root (tk.Tk): The window to draw in.
            button_text (str): The text color for the buttons.
        """
        self.root = root
        self.button_text = button_text
        self.job = None
        self.advert = ""
        self.results = queue.Queue()  # what Claude found, handed over by the background thread

        root.title("Job Details")
        root.geometry("760x640")
        root.configure(bg=BACKGROUND)
        root.protocol("WM_DELETE_WINDOW", self.close)
        self.next_check = None  # the timer that looks for Claude's answer
        self.show_paste_screen()

    def run(self):
        """Show the window and wait until it closes."""
        self.root.mainloop()
        return self.job

    def close(self):
        """Stop the waiting timer and close the window."""
        if self.next_check is not None:
            self.root.after_cancel(self.next_check)
        self.root.destroy()

    def new_screen(self, title):
        """Clear the window and start a screen with a heading."""
        for widget in self.root.winfo_children():
            widget.destroy()
        frame = tk.Frame(self.root, bg=BACKGROUND, padx=20, pady=15)
        frame.pack(expand=True, fill="both")
        self.label(frame, title, font=("Arial", 16, "bold")).pack(anchor="w", pady=(0, 10))
        return frame

    def label(self, parent, text, **options):
        """Make a label with text that shows on the light background."""
        return tk.Label(parent, text=text, bg=BACKGROUND, **{"fg": "black", "justify": "left", "wraplength": 700, **options})

    def button(self, parent, text, command, color="blue"):
        """Make a button in the same style as the control panel's."""
        return tk.Button(parent, text=text, command=command, bg=color, fg=self.button_text, font=("Arial", 12), padx=10)

    # Screen 1: paste the advert

    def show_paste_screen(self):
        """Show the paste box."""
        frame = self.new_screen("Paste the job advert")

        # The buttons are packed first, so a small window never hides them.
        buttons = tk.Frame(frame, bg=BACKGROUND)
        buttons.pack(side="bottom", fill="x", pady=(10, 0))
        self.continue_button = self.button(buttons, "Continue", self.read_advert)
        self.continue_button.pack(side="right")
        self.status = self.label(buttons, "", wraplength=550)
        self.status.pack(side="left")

        scrollbar = tk.Scrollbar(frame)
        scrollbar.pack(side="right", fill="y")
        self.advert_box = tk.Text(frame, wrap="word", height=10, yscrollcommand=scrollbar.set)
        self.advert_box.insert("1.0", self.advert)
        self.advert_box.pack(expand=True, fill="both")
        scrollbar.config(command=self.advert_box.yview)
        self.advert_box.focus_set()

    def read_advert(self):
        """Send the advert to Claude on another thread, so the window does not freeze while it waits."""
        self.advert = self.advert_box.get("1.0", tk.END).strip()
        if not self.advert:
            self.status.config(text="Paste the advert first.", fg="#b00020")
            return

        self.continue_button.config(state="disabled")
        self.advert_box.config(state="disabled")
        self.status.config(text="Reading the advert...", fg="black")
        Thread(target=self.ask_claude, args=(self.advert,), daemon=True).start()
        self.next_check = self.root.after(100, self.wait_for_form)

    def ask_claude(self, advert):
        """Runs on the background thread, which must not touch the window."""
        try:
            self.results.put(extract_job_form(advert))
        except Exception as e:
            print(f"Error reading the advert: {e}")
            self.results.put(e)

    def wait_for_form(self):
        """Look for Claude's answer, and look again shortly if it has not come yet."""
        try:
            result = self.results.get_nowait()
        except queue.Empty:
            self.next_check = self.root.after(100, self.wait_for_form)
            return

        if isinstance(result, Exception):
            self.status.config(text=f"Could not read the advert: {str(result)[:200]}", fg="#b00020")
            self.continue_button.config(state="normal")
            self.advert_box.config(state="normal")
        else:
            self.show_check_screen(result)

    # Screen 2: check and confirm

    def show_check_screen(self, form):
        """Show what Claude found, with the flags above it."""
        frame = self.new_screen("Check what was found")

        buttons = tk.Frame(frame, bg=BACKGROUND)
        buttons.pack(side="bottom", fill="x", pady=(10, 0))
        self.start_button = self.button(buttons, "Start interview", self.confirm, color="green")
        self.start_button.pack(side="right")
        self.button(buttons, "Back to the advert", self.show_paste_screen, color="gray").pack(side="left")

        self.flags_frame = tk.Frame(frame, bg=BACKGROUND)
        self.flags_frame.pack(fill="x", pady=(0, 10))

        fields = tk.Frame(frame, bg=BACKGROUND)
        fields.pack(expand=True, fill="both")
        fields.grid_columnconfigure(1, weight=1)
        fields.grid_rowconfigure(3, weight=3)
        fields.grid_rowconfigure(4, weight=1)
        years = "" if form.minimum_years is None else str(form.minimum_years)
        self.role_entry = self.add_entry(fields, 0, "Role", form.role)
        self.level_entry = self.add_entry(fields, 1, "Level", form.level)
        self.years_entry = self.add_entry(fields, 2, "Minimum years", years)
        self.must_box = self.add_list(fields, 3, "Must-have skills\n(one per line)", form.must_have_skills, 8)
        self.nice_box = self.add_list(fields, 4, "Nice-to-have skills\n(one per line)", form.nice_to_have_skills, 3)

        _, flags = self.read_form()
        self.show_flags(flags)

    def add_entry(self, parent, row, name, value):
        """Add a one-line field."""
        self.label(parent, name).grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=4)
        entry = tk.Entry(parent)
        entry.insert(0, value)
        entry.grid(row=row, column=1, sticky="ew", pady=4)
        return entry

    def add_list(self, parent, row, name, items, height):
        """Add a field with one item on each line."""
        self.label(parent, name).grid(row=row, column=0, sticky="nw", padx=(0, 10), pady=4)
        box = tk.Text(parent, wrap="word", height=height)
        box.insert("1.0", "\n".join(items))
        box.grid(row=row, column=1, sticky="nsew", pady=4)
        return box

    def read_form(self):
        """
        Read the form back from the screen, including the person's corrections.

        Returns:
            tuple[JobForm, list[Flag]]: The form and everything to flag in it.
        """
        def read_lines(box):
            return [line.strip() for line in box.get("1.0", tk.END).splitlines() if line.strip()]

        years = self.years_entry.get().strip()
        years_is_valid = years == "" or (years.isascii() and years.isdigit())
        form = JobForm(
            role=self.role_entry.get().strip(),
            level=self.level_entry.get().strip(),
            minimum_years=int(years) if years and years_is_valid else None,
            must_have_skills=read_lines(self.must_box),
            nice_to_have_skills=read_lines(self.nice_box),
        )
        flags = find_flags(form)
        if not years_is_valid:
            flags.insert(0, Flag("Minimum years: use a whole number such as 5, or leave it empty.", True))
        return form, flags

    def show_flags(self, flags):
        """Show the flags above the form, in place of any shown before."""
        self.shown_flags = flags
        for widget in self.flags_frame.winfo_children():
            widget.destroy()
        for flag in flags:
            text, color = ("Must fix", "#b00020") if flag.blocks else ("Warning", "#8a5a00")
            self.label(self.flags_frame, f"{text}: {flag.message}", fg=color).pack(anchor="w")
        if not flags:
            self.label(self.flags_frame, "Nothing is missing.", fg="#1b6e2e").pack(anchor="w")

    def confirm(self):
        """Check the form a last time. If it is fine, keep it and close the window, which lets the program continue."""
        form, flags = self.read_form()
        # A warning can be skipped, but only after it has been shown. An edit can cause a new one.
        if any(flag.blocks or flag not in self.shown_flags for flag in flags):
            self.show_flags(flags)
            return
        self.job = {**form.model_dump(), "advert": self.advert}
        self.close()
