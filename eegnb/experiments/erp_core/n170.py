"""ERP CORE face perception task (N170).

A face, a car, a scrambled face or a scrambled car is shown on each trial. The
participant presses one button for an object (face or car) and the other for a
texture (scrambled face or car).
"""

from psychopy import visual

from . import designs
from .base import ERPCoreExperiment, PRACTICE_COMPLETE, START, START_PRACTICE

INSTRUCTIONS = (
    "In this task, you will be presented with an image of an object (a face or car) or a "
    "texture. Your task is to respond whether the image is an object or a texture.\n\n"
    "If the image is an object, press {object} with your dominant hand.\n\n"
    "If the image is a texture, press {texture} with your dominant hand.\n\n"
    "Please respond as quickly and accurately as possible."
)
REMINDER = "Object = press {object}\n\nTexture = press {texture}\n\nPress either button to continue"


class ERPCoreN170(ERPCoreExperiment):
    """ERP CORE face perception task: 320 images, about 9 minutes.

    Event codes: 1-40 faces, 41-80 cars, 101-140 scrambled faces, 141-180
    scrambled cars; 201 for a correct response and 202 for an incorrect one.
    """

    component = "N170"
    stimulus_duration = 0.3
    isi_range = (1.1, 1.3)
    rest_every = 40
    image_width = 3.32

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, **kwargs):
        super().__init__("ERP CORE N170", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.n170_design(self.rng, response_mapping=self.response_mapping,
                                   isi_range=self.isi_range)

    def load_stimulus(self):
        # The images are 184 x 210 pixels; the height follows from the width.
        size = (self.image_width, self.image_width * 210 / 184)
        self.images = {path: visual.ImageStim(self.window, image=path, size=size)
                       for path in designs.n170_stimuli()["file"]}
        return self.images

    def prepare_trial(self, trial):
        self._image = self.images[trial["file"]]

    def draw_stimulus(self):
        self._image.draw()

    def _names(self):
        return dict(object=self.button_name(self.response_mapping),
                    texture=self.button_name(3 - self.response_mapping))

    def run_practice(self):
        instructions = INSTRUCTIONS.format(**self._names())
        if not self.practice:
            self.show_text(instructions + "\n\n" + START)
            return
        self.practice_trials = designs.n170_practice(
            self.rng, response_mapping=self.response_mapping, isi_range=self.isi_range)
        self.show_text(instructions + "\n\n" + START_PRACTICE)
        self.ready_set_go()
        self.run_trials(self.practice_trials, practice=True)
        self.show_text(PRACTICE_COMPLETE)

    def run_main(self):
        reminder = REMINDER.format(**self._names())
        self.show_text(reminder)
        self.ready_set_go()
        self.run_with_breaks(self.trials, self.rest_every, reminder)
