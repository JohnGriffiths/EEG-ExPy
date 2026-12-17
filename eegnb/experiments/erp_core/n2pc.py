"""ERP CORE simple visual search task (N2pc).

Twenty-four small squares are shown, twelve on each side of fixation. One is
pink, one is blue and the rest are black. The participant attends to the
square in the target colour of the block and reports whether its gap is at the
top or the bottom.
"""

from psychopy import visual
from psychopy.tools.monitorunittools import pix2deg

from . import designs
from .base import BLACK, ERPCoreExperiment, PRACTICE_COMPLETE, REST, START, START_PRACTICE

INSTRUCTIONS = (
    "In this task, an array of squares will be presented to the left and right of a fixation "
    "point.\n\n"
    "For each block of trials you will be given a target color (blue or pink). Your task is "
    "to respond whether the target color square contains a gap on the top or bottom.\n\n"
    "If the gap is on the top of the target square, press {top} with your dominant hand.\n\n"
    "If the gap is on the bottom of the target square, press {bottom} with your dominant "
    "hand.\n\n"
    "Please respond as quickly and accurately as possible and keep your eyes on the fixation "
    "point."
)
REMINDER = (
    "Your target color for this block is: {color}\n\n"
    "Top gap = {top}\n\nBottom gap = {bottom}\n\n"
    "Press either button when you are ready to continue."
)


class ERPCoreN2pc(ERPCoreExperiment):
    """ERP CORE simple visual search task: 2 blocks of 160 displays, about 9 minutes.

    Event codes, three digits: target colour (1 blue, 2 pink), target side
    (1 left, 2 right), gap of the target (1 top, 2 bottom). 201 for a correct
    response and 202 for an incorrect one.

    The top button always means a gap at the top, so ``response_mapping`` has
    no effect in this task.
    """

    component = "N2pc"
    stimulus_duration = 0.5
    isi_range = (0.9, 1.1)
    rest_every = 40
    item_size = 0.45
    gap_size = 0.30
    line_width = 2  # pixels

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, block_order=None,
                 **kwargs):
        self.block_order = block_order
        super().__init__("ERP CORE N2pc", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.n2pc_design(self.rng, block_order=self.block_order,
                                   isi_range=self.isi_range)

    def load_stimulus(self):
        line_width = float(pix2deg(self.line_width, self.window.monitor))
        self.outlines = {gap: designs.n2pc_square_vertices(gap, self.item_size, self.gap_size,
                                                           line_width)
                         for gap in ("top", "bottom", "left", "right")}
        self.colors = dict(designs.N2PC_COLORS, black=BLACK)
        self.squares = [visual.ShapeStim(self.window, vertices=self.outlines["top"],
                                         closeShape=False, lineWidth=self.line_width,
                                         lineColor=BLACK, fillColor=None, colorSpace="rgb255")
                        for _ in range(24)]
        return self.squares

    def prepare_trial(self, trial):
        items = designs.n2pc_layout(self.rng, trial["target_color"], trial["target_side"],
                                    trial["target_gap"], trial["nontarget_gap"],
                                    item_size=self.item_size)
        for square, item in zip(self.squares, items):
            square.vertices = self.outlines[item["gap"]]
            square.pos = (item["x"], item["y"])
            square.lineColor = self.colors[item["color"]]

    def draw_stimulus(self):
        self.fixation.draw()
        for square in self.squares:
            square.draw()

    def _names(self):
        return dict(top=self.button_name(1), bottom=self.button_name(2))

    def show_reminder(self, color):
        self.show_text(REMINDER.format(color=color.capitalize(), **self._names()))

    def run_block(self, block, practice=False):
        color = block["target_color"].iloc[0]
        for start in range(0, len(block), self.rest_every):
            if start:
                self.show_text(REST)
            self.show_reminder(color)
            self.ready_set_go()
            self.run_trials(block.iloc[start:start + self.rest_every], practice=practice)

    def run_practice(self):
        instructions = INSTRUCTIONS.format(**self._names())
        if not self.practice:
            self.show_text(instructions + "\n\n" + START)
            return
        self.practice_trials = designs.n2pc_practice(
            self.rng, target_color=self.trials["target_color"].iloc[0], isi_range=self.isi_range)
        self.show_text(instructions + "\n\n" + START_PRACTICE)
        self.run_block(self.practice_trials, practice=True)
        self.show_text(PRACTICE_COMPLETE)

    def run_main(self):
        blocks = list(self.trials.groupby("block", sort=True))
        for number, block in blocks:
            self.run_block(block)
            if number != blocks[-1][0]:
                self.show_text(REST)
