"""ERP CORE flankers task (ERN and LRP).

Five arrowheads are shown. The participant presses the left or right button
for the direction of the middle one, which the other four either match or
oppose.
"""

from psychopy import visual

from . import designs
from .base import BLACK, ERPCoreExperiment, PRACTICE_COMPLETE, START, START_PRACTICE

ARROW = {"left": "<", "right": ">"}

RULES = (
    "If the central arrowhead is pointing to the left\n<\npress {left}.\n\n"
    "If the central arrowhead is pointing to the right\n>\npress {right}."
)
INSTRUCTIONS = (
    "In this task, a set of five arrowheads will be presented. Your task is to respond "
    "whether the arrowhead in the center of the screen is pointing to the left or right.\n\n"
    + RULES + "\n\nPlease respond as quickly and accurately as possible."
)
REMINDER = RULES + "\n\nPress either button to continue."
REST = "Take a rest!\n\n{feedback}\n\nPress {left} or {right} when you are ready to continue."
FEEDBACK = {
    "speed_up": "Try to respond a bit faster.",
    "slow_down": "Try to respond more accurately.",
    "ok": "Great job!",
}


class ERPCoreFlankers(ERPCoreExperiment):
    """ERP CORE flankers task: 10 blocks of 40 trials, about 11 minutes.

    After each block the participant is asked to speed up if fewer than 10% of
    the responses were errors, and to be more accurate if more than 20% were.

    Event codes of the stimuli, two digits: flankers (1 compatible,
    2 incompatible), then target direction (1 left, 2 right). Event codes of
    the responses: the button pressed (1 left, 2 right) followed by the
    stimulus code, so 111, 121, 212 and 222 are correct responses.
    """

    component = "ERN, LRP"
    button_keys = ("left", "right")
    button_names = ("the LEFT arrow", "the RIGHT arrow")
    stimulus_duration = 0.2
    isi_range = (1.2, 1.4)

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, n_blocks=10,
                 **kwargs):
        self.n_blocks = n_blocks
        super().__init__("ERP CORE flankers", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.flankers_design(self.rng, n_blocks=self.n_blocks, isi_range=self.isi_range)

    def load_stimulus(self):
        self.arrows = {}
        for target in ARROW:
            for flankers in ARROW:
                text = ARROW[flankers] * 2 + ARROW[target] + ARROW[flankers] * 2
                self.arrows[target, flankers] = visual.TextStim(
                    self.window, text=text, height=1.0, color=BLACK, colorSpace="rgb255")
        return self.arrows

    def prepare_trial(self, trial):
        self._arrows = self.arrows[trial["target"], trial["flankers"]]

    def draw_stimulus(self):
        self.fixation.draw()
        self._arrows.draw()

    def response_code(self, trial, button, correct):
        return designs.flankers_response_code(button, trial["event_code"])

    def _names(self):
        return dict(left=self.button_name(1), right=self.button_name(2))

    def run_practice(self):
        instructions = INSTRUCTIONS.format(**self._names())
        if not self.practice:
            self.show_text(instructions + "\n\n" + START)
            return
        self.practice_trials = designs.flankers_practice(self.rng, isi_range=self.isi_range)
        self.show_text(instructions + "\n\n" + START_PRACTICE)
        self.ready_set_go()
        self.run_trials(self.practice_trials, practice=True)
        self.show_text(PRACTICE_COMPLETE)

    def run_main(self):
        blocks = list(self.trials.groupby("block", sort=True))
        for number, block in blocks:
            self.show_text(REMINDER.format(**self._names()))
            self.ready_set_go()
            records = self.run_trials(block)
            if number != blocks[-1][0]:
                # A trial without a response counts as an error.
                error_rate = 1 - sum(r["correct"] for r in records) / len(records)
                feedback = FEEDBACK[designs.flankers_feedback(error_rate)]
                self.show_text(REST.format(feedback=feedback, **self._names()))
