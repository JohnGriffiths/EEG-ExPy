"""ERP CORE passive auditory oddball task (MMN).

A stream of tones is played, a fifth of them 10 dB quieter than the rest,
while the participant watches a silent video and ignores the tones. There is
nothing to respond to.
"""

from time import time

from psychopy import visual

from . import designs, stimuli
from .base import EndRun, ERPCoreExperiment

INSTRUCTIONS = (
    "In this task, you will watch a silent movie while a series of tones are played over the "
    "speakers. Your only task is to watch the video. You are not required to make any "
    "responses.\n\n"
    "During the video, please keep your eyes focused on the center of the screen and try not "
    "to move your eyes around the screen.\n\n"
    "Let the experimenter know when you are ready to begin."
)
INSTRUCTIONS_NO_VIDEO = (
    "In this task, you will hear a series of tones played over the speakers. You are not "
    "required to make any responses.\n\n"
    "While the tones play, please keep your eyes focused on the center of the screen and try "
    "not to move your eyes around the screen.\n\n"
    "Let the experimenter know when you are ready to begin."
)


class ERPCoreMMN(ERPCoreExperiment):
    """ERP CORE passive auditory oddball task: 1000 tones, about 10 minutes.

    The tones are the ERP CORE sound files: 1000 Hz, 75 ms long, with the
    deviant 10 dB below the standard. ERP CORE played the standard at 80 dB
    SPL, so set the volume of the computer with a sound level meter. The
    experimenter starts the task with the space bar.

    Event codes: 80 standard, 70 deviant, 180 for the standards that open the
    sequence.

    Args:
        video: True to show the ERP CORE video, False for a blank screen, or
            the path of another video file.
        volume: volume of the tones, from 0 to 1. Both tones are scaled alike.
    """

    component = "MMN"
    isi_range = (0.45, 0.55)
    tone_duration = 0.075
    video_size = (5.0, 5.0)
    mean_trial_seconds = 0.6

    def __init__(self, duration=None, eeg=None, save_fn=None, devices=None, video=True,
                 volume=1.0, **kwargs):
        self.video = video
        self.volume = volume
        self.movie = None
        self._movie_playing = False
        super().__init__("ERP CORE MMN", duration, eeg, save_fn, devices, **kwargs)

    def make_design(self):
        return designs.mmn_design(self.rng, isi_range=self.isi_range)

    def load_stimulus(self):
        from psychopy import sound

        standard, deviant = stimuli.mmn_sounds()
        self.sounds = {"standard": sound.Sound(str(standard)), "deviant": sound.Sound(str(deviant))}
        for tone in self.sounds.values():
            tone.setVolume(self.volume)
        if self.video:
            path = stimuli.mmn_video() if self.video is True else self.video
            self.movie = visual.MovieStim(self.window, filename=str(path), size=self.video_size,
                                          units="deg", loop=True, noAudio=True, autoStart=False)
        return self.sounds

    def wait_until(self, t):
        # Keep the video running, a frame at a time, until just before time t.
        while self._movie_playing and t - self.clock.getTime() > 2 * self.frame_period:
            self._poll()
            self.movie.draw()
            self.window.flip()
        super().wait_until(t)

    def present_stimulus(self, idx, record=None):
        tone = self.sounds[record["stim_type"]]
        tone.stop()
        tone.play()
        self.send_marker(record["event_code"])
        onset = self.clock.getTime()
        record["onset"] = onset
        return onset + self.tone_duration + record["isi"]

    def run_practice(self):
        self.show_text(INSTRUCTIONS if self.movie else INSTRUCTIONS_NO_VIDEO, keys=["space"])

    def run_trials(self, trials, practice=False):
        self.flip()
        if self.movie:
            self.movie.play()
            self._movie_playing = True
        try:
            next_onset = self.clock.getTime() + 0.5
            for idx in trials.index:
                if self.duration and time() - self._start_time > self.duration:
                    raise EndRun("duration reached")
                record = self.start_trial(idx, practice)
                self.wait_until(next_onset)
                self._results.append(record)
                next_onset = self.present_stimulus(idx, record)
            self.wait_until(next_onset)
        finally:
            self._movie_playing = False
            if self.movie:
                self.movie.stop()

    def run_main(self):
        self.ready_set_go()
        self.run_trials(self.trials)
