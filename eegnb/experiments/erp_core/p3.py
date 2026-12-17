"""ERP CORE active visual oddball task (P3).

The letters A to E are shown one at a time. In each block one of them is the
target, so targets make up a fifth of the trials. The participant presses one
button for the target and the other for every other letter.
"""

from psychopy import visual

from . import designs
from .base import BLACK, ERPCoreExperiment, PRACTICE_COMPLETE, REST, START, START_PRACTICE

INSTRUCTIONS = (
    "In this task, a letter (A, B, C, D, or E) will be presented in the center of the screen.\n\n"
    "For each block of trials, you will be given a target letter. Your task is to respond "
    "whether the letter presented matches your target letter or does not match your target "
    "letter.\n\n"
    "If the letter matches your target letter, press {target} with your dominant hand.\n\n"
    "If the letter does not match your target letter, press {nontarget} with your dominant "
    "hand.\n\n"
    "Please respond as quickly and accurately as possible."
)
BLOCK = (
    "Your target for this block is:\n\n{letter}\n\n"
    "Target = {target}\n\nNon-Target = {nontarget}\n\nPress either button to continue."
)


class ERPCoreP3(ERPCoreExperiment):
    """ERP CORE active visual oddball task: 5 blocks of 40 letters, about 6 minutes.

    Event codes: target letter number then shown letter number (11, 22, ... 55
    are targets); 201 for a correct response and 202 for an incorrect one.
    """

    component = "P3"
    stimulus_duration = 0.2
    isi_range = (1.2, 1.4)

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, block_order=None,
                 **kwargs):
        self.block_order = block_order
        super().__init__("ERP CORE P3", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.p3_design(self.rng, block_order=self.block_order,
                                 response_mapping=self.response_mapping, isi_range=self.isi_range)

    def load_stimulus(self):
        self.letters = {letter: visual.TextStim(self.window, text=letter, height=2.5, color=BLACK,
                                                colorSpace="rgb255")
                        for letter in designs.P3_LETTERS}
        return self.letters

    def prepare_trial(self, trial):
        self._letter = self.letters[trial["letter"]]

    def draw_stimulus(self):
        self.fixation.draw()
        self._letter.draw()

    def _names(self):
        return dict(target=self.button_name(self.response_mapping),
                    nontarget=self.button_name(3 - self.response_mapping))

    def show_block_instructions(self, letter):
        self.show_text(BLOCK.format(letter=letter, **self._names()))

    def run_practice(self):
        instructions = INSTRUCTIONS.format(**self._names())
        if not self.practice:
            self.show_text(instructions + "\n\n" + START)
            return
        target = int(self.rng.integers(1, len(designs.P3_LETTERS) + 1))
        self.practice_trials = designs.p3_practice(
            self.rng, target=target, response_mapping=self.response_mapping,
            isi_range=self.isi_range)
        self.show_text(instructions + "\n\n" + START_PRACTICE)
        self.show_block_instructions(designs.P3_LETTERS[target - 1])
        self.ready_set_go()
        self.run_trials(self.practice_trials, practice=True)
        self.show_text(PRACTICE_COMPLETE)

    def run_main(self):
        blocks = list(self.trials.groupby("block", sort=True))
        for number, block in blocks:
            self.show_block_instructions(block["target_letter"].iloc[0])
            self.ready_set_go()
            self.run_trials(block)
            if number != blocks[-1][0]:
                self.show_text(REST)
