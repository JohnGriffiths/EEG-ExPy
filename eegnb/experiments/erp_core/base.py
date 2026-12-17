"""Shared machinery of the ERP CORE tasks.

Unlike the other eeg-expy experiments, which show stimuli for a set length of
time, these tasks run through a fixed list of trials, collect a keypress on
each one, and send the ERP CORE event code for every stimulus and response.
"""

import json
from pathlib import Path
from time import sleep, time

import numpy as np
import pandas as pd
from psychopy import core, event, monitors, visual
from psychopy.tools.monitorunittools import pix2deg

from eegnb import generate_save_fn
from eegnb.experiments.Experiment import BaseExperiment
from eegnb.experiments.realtime import high_priority_section

from .designs import RESPONSE_CORRECT, RESPONSE_INCORRECT

BACKGROUND = (100, 100, 100)
BLACK = (0, 0, 0)
WHITE = (255, 255, 255)

READY_SET_GO = ("Ready", "Set", "Go")
START = "Press either button to begin."
START_PRACTICE = "Press either button to begin the practice trials."
PRACTICE_COMPLETE = "Practice trials complete!\n\nPlease wait for the experimenter."
REST = "Take a rest!\n\nPress either button when you are ready to continue."
COMPLETE = "You have now completed the experiment.\n\nThank you for participating."


# Attributes left out of the saved settings: data, and settings of the other
# eeg-expy experiments that play no part here.
_NOT_SETTINGS = ("trials", "practice_trials", "events", "parameter", "instruction_text", "iti",
                 "soa", "jitter", "markernames", "n_trials", "use_vr", "stereoscopic",
                 "left_eye_x_pos", "right_eye_x_pos", "window_size", "window")


class EndRun(Exception):
    """Raised inside a run to end it early: Escape was pressed, or the time ran out."""


def fit_text_height(text, height, wrap_width, max_height):
    """Letter height at which a text fits the screen.

    Estimates the number of lines the text takes when wrapped, and shrinks
    the letters until the lines fit in max_height. All sizes in degrees.
    """
    while height > 0.2:
        characters_per_line = max(wrap_width / (0.5 * height), 1)
        lines = sum(max(1, int(np.ceil(len(line) / characters_per_line)))
                    for line in text.split("\n"))
        if lines * height * 1.25 <= max_height:
            break
        height *= 0.9
    return height


class ERPCoreExperiment(BaseExperiment):
    """Base class of the ERP CORE tasks.

    A task provides its trial list (``make_design``), its stimuli
    (``load_stimulus``), how one trial is shown (``present_stimulus``) and the
    order of instructions, blocks and breaks (``run_practice``, ``run_main``).

    Args:
        duration: stop after this many seconds of the main task. By default
            the task runs to the end of its trial list.
        eeg: EEG device to record from and send event codes to.
        save_fn: file name of the recording. The trial list, the list of event
            codes and the run settings are saved next to it.
        devices: further devices that receive the event codes.
        practice: run the practice trials before the main task. No event codes
            are sent during practice.
        response_mapping: 1 or 2. Swaps which button goes with which answer,
            for counterbalancing over participants.
        seed: seed of the random trial order. By default a new one is drawn,
            and saved with the run settings.
        use_fullscr, screen_num: as for the other experiments.
        monitor: name of a PsychoPy monitor calibration. Stimulus sizes are in
            degrees of visual angle, so this must describe the real display.
        screen_width_cm, viewing_distance_cm: describe the display here
            instead of naming a calibration. ERP CORE used a viewing distance
            of 100 cm.
        photodiode: flash a white square in the bottom left corner whenever a
            stimulus is on, for measuring the display delay with a photosensor.
        autopilot: let simulated keypresses answer the trials and step through
            the instructions, to check an installation or the timing.
    """

    component = ""
    button_keys = ("up", "down")
    button_names = ("the UP arrow", "the DOWN arrow")
    text_height = 0.7
    stimulus_duration = 0.2
    isi_range = (1.2, 1.4)
    mean_trial_seconds = 1.5

    def __init__(self, exp_name, duration=None, eeg=None, save_fn=None, devices=None, *,
                 practice=True, response_mapping=1, seed=None, use_fullscr=True, screen_num=0,
                 monitor="testMonitor", screen_width_cm=None, viewing_distance_cm=None,
                 photodiode=False, autopilot=False):
        if response_mapping not in (1, 2):
            raise ValueError("response_mapping must be 1 or 2")
        self.practice = practice
        self.response_mapping = response_mapping
        self.seed = int(np.random.SeedSequence().entropy % 2**32) if seed is None else seed
        self.rng = np.random.default_rng(self.seed)
        self.monitor = monitor
        self.screen_width_cm = screen_width_cm
        self.viewing_distance_cm = viewing_distance_cm
        self.photodiode = photodiode
        self.autopilot = autopilot

        design = self.make_design()
        super().__init__(exp_name, duration, eeg, save_fn, n_trials=len(design), iti=0, soa=0,
                         jitter=0, use_vr=False, use_fullscr=use_fullscr, screen_num=screen_num,
                         devices=devices or [])
        self.trials = design
        self.practice_trials = None
        self.events = []
        self.status = "not run"
        self._results = []
        self._response = None
        self._simulated = None
        self._send_markers = True
        self._recording = False

    # To be provided by each task ------------------------------------------

    def make_design(self):
        """Return the trial list of the main task, as a DataFrame."""
        raise NotImplementedError

    def run_practice(self):
        """Show the instructions and, if ``self.practice``, the practice trials."""
        raise NotImplementedError

    def run_main(self):
        """Run the blocks of the main task."""
        raise NotImplementedError

    def prepare_trial(self, trial):
        """Set up the stimuli of a trial. Called before the trial starts, while
        the previous interval is still running."""

    def draw_stimulus(self):
        """Draw the stimulus set up by ``prepare_trial``."""
        raise NotImplementedError

    def load_stimulus(self):
        raise NotImplementedError

    def present_stimulus(self, idx, record=None):
        """Show one trial: the stimulus for ``stimulus_duration``, then the
        fixation point. Returns the time at which the next trial is due."""
        onset = self.flip(self.draw_stimulus, marker=record["event_code"], stimulus=True)
        record["onset"] = onset
        self.open_response(record, onset)
        self.next_flip(onset + self.stimulus_duration)
        offset = self.flip(self.draw_fixation)
        return offset + record["isi"]

    def response_code(self, trial, button, correct):
        return RESPONSE_CORRECT if correct else RESPONSE_INCORRECT

    # Event codes -------------------------------------------------------------

    def send_marker(self, code, timestamp=None, kind="stimulus"):
        """Send an event code to the recording devices and note it in the log."""
        code = int(code)
        timestamp = time() if timestamp is None else timestamp
        sent = self._send_markers
        if sent:
            if self.eeg:
                marker = [code] if self.eeg.backend == "muselsl" else code
                self.eeg.push_sample(marker=marker, timestamp=timestamp)
            for device in self.devices:
                device.push_sample(marker=code, timestamp=timestamp)
        self.events.append(dict(time=timestamp, code=code, kind=kind, sent=sent))

    # Drawing and timing --------------------------------------------------------

    def _on_flip(self, marker):
        self._flip_time = self.clock.getTime()
        if marker is not None:
            self.send_marker(marker)

    def flip(self, draw=None, marker=None, stimulus=False):
        """Draw and show a new screen. Returns the time it appeared.

        The event code, if any, is sent at the moment the screen is shown.
        """
        if draw is not None:
            draw()
        if stimulus and self.photodiode:
            self.photodiode_patch.draw()
        self.window.callOnFlip(self._on_flip, marker)
        self.window.flip()
        return self._flip_time

    def wait_until(self, t):
        """Wait until time t on the experiment clock, watching the keyboard."""
        while True:
            self._poll()
            remaining = t - self.clock.getTime()
            if remaining <= 0:
                return
            sleep(min(remaining, 0.001))

    def next_flip(self, t):
        """Wait for the screen refresh nearest to time t."""
        self.wait_until(t - self.frame_period / 2)

    def draw_fixation(self):
        self.fixation.draw()

    # Responses ---------------------------------------------------------------

    def open_response(self, record, onset):
        """Start accepting a response to the trial with this record.

        The first press of a response button, up to the onset of the next
        stimulus, is taken as the response."""
        self._response = dict(record=record, onset=onset)
        if self.autopilot:
            button = record["correct_button"]
            if self.rng.random() > 0.9:
                button = 3 - button
            self._simulated = (onset + self.rng.uniform(0.35, 0.6), self.button_keys[button - 1])

    def close_response(self):
        self._response = None
        self._simulated = None

    def _poll(self):
        for key, t in event.getKeys(timeStamped=self.clock):
            if key == "escape":
                raise EndRun("aborted")
            self._on_key(key, t)
        if self._simulated and self.clock.getTime() >= self._simulated[0]:
            t, key = self._simulated
            self._simulated = None
            self._on_key(key, t)

    def _on_key(self, key, t):
        if self._response is None or key not in self.button_keys:
            return
        record, onset = self._response["record"], self._response["onset"]
        self._response = None
        button = self.button_keys.index(key) + 1
        correct = button == record["correct_button"]
        code = self.response_code(record, button, correct)
        # Time of the keypress itself, which is a little before now.
        self.send_marker(code, timestamp=time() - (self.clock.getTime() - t), kind="response")
        record.update(response_button=button, response_code=code, correct=correct, rt=t - onset)

    def start_trial(self, idx, practice):
        """Make the record of a trial, to be filled in as the trial runs."""
        trials = self.practice_trials if practice else self.trials
        record = trials.loc[idx].to_dict()
        record.update(practice=practice, onset=np.nan, response_button=np.nan,
                      response_code=np.nan, correct=False, rt=np.nan)
        return record

    # Screens of text ---------------------------------------------------------

    def text(self, text, height=None):
        wrap = 0.9 * self.screen_deg[0]
        height = fit_text_height(text, height or self.text_height, wrap, 0.9 * self.screen_deg[1])
        return visual.TextStim(self.window, text=text, height=height, color=BLACK,
                               colorSpace="rgb255", wrapWidth=wrap)

    def wait_key(self, keys=None):
        """Wait for one of the keys (by default a response button or the space bar)."""
        keys = list(keys or self.button_keys + ("space",))
        event.clearEvents()
        start = self.clock.getTime()
        while True:
            for key in event.getKeys():
                if key == "escape":
                    raise EndRun("aborted")
                if key in keys:
                    return key
            if self.autopilot and self.clock.getTime() - start > 0.2:
                return keys[0]
            sleep(0.005)

    def show_text(self, text, duration=None, keys=None):
        """Show a screen of text until a key is pressed, or for a set duration."""
        shown = self.flip(self.text(text).draw)
        if duration is None:
            self.wait_key(keys)
        else:
            self.wait_until(shown + duration)

    def ready_set_go(self, duration=1.0):
        for word in READY_SET_GO:
            shown = self.flip(self.text(word, height=1.0).draw)
            self.next_flip(shown + duration)

    # Running trials ------------------------------------------------------------

    def run_trials(self, trials, practice=False):
        """Run a run of trials, given as rows of the main or practice trial list.

        Starts with a blank interval, then shows one trial after the other.
        Returns the records of the trials."""
        self._send_markers = not practice
        shown = self.flip(self.draw_fixation)
        next_onset = shown + self.rng.uniform(*self.isi_range)
        first = len(self._results)
        for idx in trials.index:
            if self.duration and not practice and time() - self._start_time > self.duration:
                raise EndRun("duration reached")
            record = self.start_trial(idx, practice)
            self.prepare_trial(record)
            self.next_flip(next_onset)
            self.close_response()
            self._results.append(record)
            next_onset = self.present_stimulus(idx, record)
        # Leave the last trial its full interval, for the response and the epoch.
        self.next_flip(next_onset)
        self.close_response()
        return self._results[first:]

    def run_with_breaks(self, trials, rest_every, reminder):
        """Run trials with a break after every ``rest_every`` of them."""
        for start in range(0, len(trials), rest_every):
            if start:
                self.show_text(REST)
                self.show_text(reminder)
                self.ready_set_go()
            self.run_trials(trials.iloc[start:start + rest_every])

    def button_name(self, button):
        return self.button_names[button - 1]

    # Setting up, running, saving ------------------------------------------------

    def setup(self, instructions=True):
        custom = self.screen_width_cm or self.viewing_distance_cm
        monitor = self.monitor
        if custom:
            monitor = monitors.Monitor("erp_core", width=self.screen_width_cm or 40.5,
                                       distance=self.viewing_distance_cm or 100.0)
        self.window = visual.Window(self.window_size, monitor=monitor, units="deg",
                                    screen=self.screen_num, fullscr=self.use_fullscr,
                                    color=BACKGROUND, colorSpace="rgb255", allowGUI=False)
        if custom:
            self.window.monitor.setSizePix([int(n) for n in self.window.size])
        self.window.mouseVisible = False
        self.screen_pixels = [int(n) for n in self.window.size]
        self.screen_deg = [float(pix2deg(n, self.window.monitor)) for n in self.screen_pixels]
        self.frame_rate = self.window.getActualFrameRate() or 60.0
        self.frame_period = 1.0 / self.frame_rate
        self.clock = core.Clock()
        self._flip_time = 0.0
        self.fixation = visual.Circle(self.window, radius=0.075, edges=32, fillColor=WHITE,
                                      lineColor=None, colorSpace="rgb255")
        self.photodiode_patch = visual.Rect(self.window, width=0.1, height=0.15, units="norm",
                                            pos=(-0.95, -0.925), fillColor=WHITE, lineColor=None,
                                            colorSpace="rgb255")
        self.stim = self.load_stimulus()

        if self.eeg and self.save_fn is None and self.eeg.backend not in ["serialport", "kernelflow"]:
            run_id = int(self.rng.integers(1000, 10000))
            self.save_fn = generate_save_fn(self.eeg.device_name, self.name.replace(" ", "_"),
                                            run_id, run_id, data_dir="unnamed")
            print(f"No path for a save file was passed to the experiment. Saving data to {self.save_fn}")
        return True

    def expected_duration(self):
        """Rough upper limit on the length of the main task, in seconds."""
        return 1.25 * self.mean_trial_seconds * len(self.trials) + 300

    def _start_recording(self):
        if self.eeg:
            self.flip(self.text("Starting the recording...").draw)
            print("Wait for the EEG-stream to start...")
            self.eeg.start(self.save_fn, duration=self.duration or self.expected_duration())
            print("EEG Stream started")
            self._recording = True

    def _stop_recording(self):
        if self._recording:
            self._recording = False
            self.eeg.stop()

    def run(self, instructions=True):
        """Run the task. Returns True if it ran to the end.

        instructions: show the opening instructions and practice trials.
        """
        self.window = None
        self.status = "completed"
        try:
            self.setup(instructions)
            with high_priority_section():
                event.clearEvents()
                if instructions:
                    self.run_practice()
                self._start_recording()
                self._start_time = time()
                self.run_main()
                self.flip(self.text(COMPLETE).draw)
                self._stop_recording()
                self.save()
                self.wait_key()
        except EndRun as end:
            self.status = str(end)
        finally:
            self._stop_recording()
            self.save()
            if self.window is not None:
                self.window.close()
        return self.status == "completed"

    def results(self):
        """Trials run so far, with onset times, responses and reaction times."""
        return pd.DataFrame(self._results)

    def settings(self):
        """The settings of this run, for the record saved with the data."""
        values = {}
        for name, value in vars(self).items():
            if name.startswith("_") or name in _NOT_SETTINGS:
                continue
            try:
                json.dumps(value)
            except TypeError:
                continue  # stimuli, devices and the like
            values[name] = value
        values.update(component=self.component, experiment=type(self).__name__,
                      stimulus_duration=self.stimulus_duration, isi_range=list(self.isi_range),
                      button_keys=list(self.button_keys),
                      device=getattr(self.eeg, "device_name", None),
                      save_fn=str(self.save_fn) if self.save_fn else None)
        return values

    def save(self):
        """Save the trials, event codes and settings next to the recording."""
        if not self.save_fn:
            return
        stem = Path(self.save_fn).with_suffix("")
        stem.parent.mkdir(parents=True, exist_ok=True)
        self.results().to_csv(f"{stem}_trials.csv", index=False)
        pd.DataFrame(self.events, columns=["time", "code", "kind", "sent"]).to_csv(
            f"{stem}_events.csv", index=False)
        with open(f"{stem}_settings.json", "w") as f:
            json.dump(self.settings(), f, indent=2, default=str)
