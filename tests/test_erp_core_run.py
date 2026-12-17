"""Run each ERP CORE task from start to finish on a simulated display.

The window, the stimuli, the keyboard and the clock are replaced, so a whole
task runs in a moment and needs no screen. What is checked is the order of
events: the codes sent, the timing asked for, the responses and the saved files.
"""

import math
import sys
from contextlib import nullcontext

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("psychopy")

import psychopy
from psychopy import visual

from eegnb.experiments import erp_core
from eegnb.experiments.erp_core import base, mmn, n2pc

from erp_core_fixtures import erp_core_stimuli  # noqa: F401

FRAME = 1 / 60


class Sim:
    """The simulated clock, screen and keyboard."""

    def __init__(self):
        self.now = 0.0
        self.keys = []       # (time, key) still to be pressed
        self.flips = 0
        self.closed = False

    def sleep(self, seconds):
        self.now += seconds

    def time(self):
        return 1_000_000 + self.now

    def get_keys(self, keyList=None, timeStamped=None):
        due = [k for k in self.keys if k[0] <= self.now]
        self.keys = [k for k in self.keys if k[0] > self.now]
        return [(key, t) if timeStamped else key for t, key in due]


class Stim:
    def __init__(self, *args, **kwargs):
        self.kwargs = kwargs

    def draw(self):
        pass

    play = stop = draw

    def setVolume(self, volume):
        pass


@pytest.fixture
def sim(monkeypatch, erp_core_stimuli):
    sim = Sim()

    class Window:
        def __init__(self, *args, **kwargs):
            self.size = np.array([1280, 1024])
            self.monitor = None
            self.pending = []

        def callOnFlip(self, function, *args):
            self.pending.append((function, args))

        def flip(self):
            # A flip lands on the next screen refresh.
            sim.now = (math.floor(sim.now / FRAME + 1e-9) + 1) * FRAME
            sim.flips += 1
            pending, self.pending = self.pending, []
            for function, args in pending:
                function(*args)

        def getActualFrameRate(self):
            return 60.0

        def close(self):
            sim.closed = True

    class Clock:
        def getTime(self):
            return sim.now

    for name in ("TextStim", "Circle", "Rect", "ImageStim", "ShapeStim", "MovieStim"):
        monkeypatch.setattr(visual, name, Stim)
    monkeypatch.setattr(visual, "Window", Window)
    monkeypatch.setattr(base.core, "Clock", Clock)
    monkeypatch.setattr(base.event, "getKeys", sim.get_keys)
    monkeypatch.setattr(base.event, "clearEvents", lambda: None)
    monkeypatch.setattr(base, "sleep", sim.sleep)
    monkeypatch.setattr(base, "time", sim.time)
    monkeypatch.setattr(mmn, "time", sim.time)
    monkeypatch.setattr(base, "pix2deg", lambda pixels, monitor: pixels / 50)
    monkeypatch.setattr(n2pc, "pix2deg", lambda pixels, monitor: pixels / 50)
    monkeypatch.setattr(base, "high_priority_section", nullcontext)
    sound = type(sys)("psychopy.sound")
    sound.Sound = Stim
    monkeypatch.setitem(sys.modules, "psychopy.sound", sound)
    monkeypatch.setattr(psychopy, "sound", sound, raising=False)
    return sim


class Recorder:
    backend = "brainflow"
    device_name = "synthetic"

    def __init__(self):
        self.markers = []
        self.started = self.stopped = False

    def start(self, fn, duration=None):
        self.started, self.duration = True, duration

    def stop(self):
        self.stopped = True

    def push_sample(self, marker, timestamp, marker_name=None):
        self.markers.append(marker)


# name, settings that shorten the run, seconds a stimulus stays on
TASKS = [
    ("erpcore-P3", dict(block_order=[2, 5]), 0.2),
    ("erpcore-N170", dict(), 0.3),
    ("erpcore-N2pc", dict(block_order=["pink"]), 0.5),
    ("erpcore-N400", dict(), 0.2),
    ("erpcore-flankers", dict(n_blocks=2), 0.2),
    ("erpcore-MMN", dict(), 0.075),
]


@pytest.mark.parametrize("name, settings, stimulus_duration", TASKS, ids=[t[0] for t in TASKS])
def test_task_runs_to_the_end(sim, tmp_path, name, settings, stimulus_duration):
    eeg = Recorder()
    save_fn = tmp_path / "recording.csv"
    task = erp_core.ERP_CORE_EXPERIMENTS[name](eeg=eeg, save_fn=save_fn, seed=11, autopilot=True,
                                               **settings)
    design = task.trials.copy()
    assert task.run() is True
    assert task.status == "completed" and eeg.started and eeg.stopped and sim.closed
    assert eeg.duration > task.mean_trial_seconds * len(design)

    results = task.results()
    main = results[~results["practice"]].reset_index(drop=True)
    events = pd.DataFrame(task.events)
    sent = events[events["sent"]]
    stimuli = sent[sent["kind"] == "stimulus"]["code"].tolist()
    assert eeg.markers == sent["code"].tolist()

    # every trial of the design was shown, in order, with its own code
    assert main["event_code"].tolist() == design["event_code"].tolist()
    if name == "erpcore-N400":
        expected = np.column_stack([design["prime_code"], design["event_code"]]).ravel().tolist()
    else:
        expected = design["event_code"].tolist()
    assert stimuli == expected

    # each stimulus comes one stimulus duration plus one interval after the last
    onsets = main["onset"].to_numpy()
    gaps = np.diff(onsets)
    wanted = stimulus_duration + main["isi"].to_numpy()[:-1]
    if name == "erpcore-N400":
        wanted = wanted + stimulus_duration + main["prime_isi"].to_numpy()[1:]
    same_run = gaps < 5      # leaves out the gaps that hold a break
    tolerance = 0.001 if name == "erpcore-MMN" else 1.01 * FRAME
    assert same_run.mean() > 0.9
    assert np.abs(gaps - wanted)[same_run].max() <= tolerance

    if name == "erpcore-MMN":
        assert not (events["kind"] == "response").any()
    else:
        # the simulated participant answers every trial, mostly correctly
        assert main["rt"].between(0.35, 0.6).all()
        assert 0.8 < main["correct"].mean() < 1.0
        assert (main["correct"] == (main["response_button"] == main["correct_button"])).all()
        responses = sent[sent["kind"] == "response"]["code"].tolist()
        assert responses == main["response_code"].astype(int).tolist()
        if name == "erpcore-flankers":
            assert (main["response_code"] == 100 * main["response_button"] + main["event_code"]).all()
        else:
            assert (main["response_code"] == np.where(main["correct"], 201, 202)).all()
        # practice ran first and sent nothing to the recording
        practice = results[results["practice"]]
        assert len(practice) == 10 and results["practice"].iloc[:10].all()
        assert not events[~events["sent"]].empty and (~events["sent"]).sum() >= 10

    saved = pd.read_csv(tmp_path / "recording_trials.csv")
    assert len(saved) == len(results)
    assert len(pd.read_csv(tmp_path / "recording_events.csv")) == len(events)
    settings_file = pd.read_json(tmp_path / "recording_settings.json", typ="series")
    assert settings_file["seed"] == 11 and settings_file["status"] == "completed"


def test_markers_for_a_muse_are_lists(sim, tmp_path):
    eeg = Recorder()
    eeg.backend = "muselsl"
    task = erp_core.ERPCoreFlankers(eeg=eeg, save_fn=tmp_path / "r.csv", n_blocks=1,
                                    autopilot=True)
    task.run(instructions=False)
    assert len(eeg.markers) == 80 and all(isinstance(m, list) for m in eeg.markers)


def test_no_instructions_means_no_practice(sim):
    task = erp_core.ERPCoreFlankers(n_blocks=1, autopilot=True)
    assert task.run(instructions=False) is True
    assert len(task.results()) == 40 and not task.results()["practice"].any()


def test_keypresses_are_scored(sim):
    task = erp_core.ERPCoreFlankers(n_blocks=1, practice=False, seed=3)
    first = task.trials.iloc[0]
    wrong_button = 3 - first["correct_button"]
    wrong = ("left", "right")[wrong_button - 1]
    # Space passes the two screens of text; the first arrowheads then come on
    # about five seconds in. Answer them wrongly, press again, then stop.
    sim.keys = [(0.3, "space"), (0.6, "space"), (5.5, wrong), (5.6, wrong), (6.0, "escape")]
    assert task.run() is False and task.status == "aborted"
    results = task.results()
    assert len(results) == 1
    trial = results.iloc[0]
    assert trial["response_button"] == wrong_button and not trial["correct"]
    assert np.isclose(trial["rt"], 5.5 - trial["onset"]) and 0.3 < trial["rt"] < 0.8
    assert trial["response_code"] == 100 * wrong_button + first["event_code"]
    responses = [e for e in task.events if e["kind"] == "response"]
    assert len(responses) == 1          # only the first press counts
    assert np.isclose(responses[0]["time"], 1_000_000 + 5.5)


def test_escape_stops_the_run_and_the_recording(sim, tmp_path):
    eeg = Recorder()
    task = erp_core.ERPCoreP3(eeg=eeg, save_fn=tmp_path / "r.csv", autopilot=True, practice=False)
    sim.keys = [(60.0, "escape")]
    assert task.run() is False
    assert task.status == "aborted" and eeg.stopped and sim.closed
    saved = pd.read_csv(tmp_path / "r_trials.csv")
    assert 0 < len(saved) < 200


def test_duration_cuts_the_task_short(sim):
    task = erp_core.ERPCoreN170(duration=30, autopilot=True)
    assert task.run(instructions=False) is False
    assert task.status == "duration reached"
    assert 15 < len(task.results()) < 25


def test_text_is_shrunk_to_fit_the_screen():
    assert base.fit_text_height("short", 0.7, 20, 15) == 0.7
    assert base.fit_text_height("a long line of text " * 60, 0.7, 20, 15) < 0.7
