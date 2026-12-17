"""ERP CORE word pair judgement task (N400).

A red prime word is followed by a green target word. The participant presses
one button if the two words are related and the other if they are not.
"""

from psychopy import visual

from . import designs
from .base import ERPCoreExperiment, PRACTICE_COMPLETE, START, START_PRACTICE

PRIME_COLOR = (100, 0, 0)
TARGET_COLOR = (0, 90, 0)

INSTRUCTIONS = (
    "In this task, a pair of words will be presented in the center of the screen: one red "
    "word followed by one green word.\n\n"
    "Your task is to respond whether the two words are related to each other or unrelated to "
    "each other.\n\n"
    "If the green word is related to the red word, press {related}.\n\n"
    "If the green word is unrelated to the red word, press {unrelated}.\n\n"
    "Try to respond as quickly and accurately as possible."
)
REMINDER = "Related = {related}\n\nUnrelated = {unrelated}\n\nPress either button to continue."


class ERPCoreN400(ERPCoreExperiment):
    """ERP CORE word pair judgement task: 120 word pairs, about 7 minutes.

    Event codes, three digits: word (1 prime, 2 target), relatedness
    (1 related, 2 unrelated), word list (1 or 2). So 211 and 212 are related
    targets and 221 and 222 unrelated targets. 201 for a correct response and
    202 for an incorrect one.
    """

    component = "N400"
    stimulus_duration = 0.2
    prime_isi_range = (0.9, 1.1)
    isi_range = (1.4, 1.6)
    rest_every = 20
    mean_trial_seconds = 2.9

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, **kwargs):
        super().__init__("ERP CORE N400", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.n400_design(self.rng, response_mapping=self.response_mapping,
                                   prime_isi_range=self.prime_isi_range, isi_range=self.isi_range)

    def load_stimulus(self):
        self.prime = visual.TextStim(self.window, text="", height=1.0, color=PRIME_COLOR,
                                     colorSpace="rgb255")
        self.target = visual.TextStim(self.window, text="", height=1.0, color=TARGET_COLOR,
                                      colorSpace="rgb255")
        return [self.prime, self.target]

    def prepare_trial(self, trial):
        self.prime.text = trial["prime"]
        self.target.text = trial["target"]

    def _draw_prime(self):
        self.prime.draw()
        self.fixation.draw()

    def _draw_target(self):
        self.target.draw()
        self.fixation.draw()

    def present_stimulus(self, idx, record=None):
        prime_onset = self.flip(self._draw_prime, marker=record["prime_code"], stimulus=True)
        record["prime_onset"] = prime_onset
        self.next_flip(prime_onset + self.stimulus_duration)
        prime_offset = self.flip(self.draw_fixation)
        self.next_flip(prime_offset + record["prime_isi"])

        onset = self.flip(self._draw_target, marker=record["event_code"], stimulus=True)
        record["onset"] = onset
        self.open_response(record, onset)
        self.next_flip(onset + self.stimulus_duration)
        offset = self.flip(self.draw_fixation)
        return offset + record["isi"]

    def _names(self):
        return dict(related=self.button_name(self.response_mapping),
                    unrelated=self.button_name(3 - self.response_mapping))

    def run_practice(self):
        instructions = INSTRUCTIONS.format(**self._names())
        if not self.practice:
            self.show_text(instructions + "\n\n" + START)
            return
        self.practice_trials = designs.n400_practice(
            self.rng, response_mapping=self.response_mapping,
            prime_isi_range=self.prime_isi_range, isi_range=self.isi_range)
        self.show_text(instructions + "\n\n" + START_PRACTICE)
        self.ready_set_go()
        self.run_trials(self.practice_trials, practice=True)
        self.show_text(PRACTICE_COMPLETE)

    def run_main(self):
        reminder = REMINDER.format(**self._names())
        self.show_text(reminder)
        self.ready_set_go()
        self.run_with_breaks(self.trials, self.rest_every, reminder)
