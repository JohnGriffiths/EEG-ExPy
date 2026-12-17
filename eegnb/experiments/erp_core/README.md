# ERP CORE experiments

Ports of the six tasks of the [ERP CORE](https://erpinfo.org/erp-core)
(Kappenman, Farrens, Zhang, Stewart & Luck, 2021, *NeuroImage* 225, 117465),
which between them elicit seven ERP components. They are ported from the
ERP CORE Presentation scripts (version 11.20.18), whose default settings are
those of the published recordings.

| Name | Class | Task | Component | Trials | Length |
|---|---|---|---|---|---|
| `erpcore-N170` | `ERPCoreN170` | Face perception | N170 | 320 | 9 min |
| `erpcore-MMN` | `ERPCoreMMN` | Passive auditory oddball | MMN | 1000 | 10 min |
| `erpcore-N2pc` | `ERPCoreN2pc` | Simple visual search | N2pc | 320 | 9 min |
| `erpcore-N400` | `ERPCoreN400` | Word pair judgement | N400 | 120 | 7 min |
| `erpcore-P3` | `ERPCoreP3` | Active visual oddball | P3 | 200 | 6 min |
| `erpcore-flankers` | `ERPCoreFlankers` | Flankers | ERN, LRP | 400 | 11 min |

Lengths leave out the practice trials and the breaks, which the participant ends.

## Running a task

```python
from eegnb import generate_save_fn
from eegnb.devices.eeg import EEG
from eegnb.experiments.erp_core import ERPCoreP3

eeg = EEG(device="cyton")
save_fn = generate_save_fn("cyton", "erpcore-P3", subject_id=1, session_nb=1)
ERPCoreP3(eeg=eeg, save_fn=save_fn, screen_width_cm=53, viewing_distance_cm=100).run()
```

or `eegnb runexp -ex erpcore-P3 -ed cyton`, or pick the task in the interactive
prompt (`eegnb runexp -ip`), which does not ask for a duration for these tasks.

A task runs through its whole trial list; `duration` is only for cutting a run
short. Responses are the up and down arrow keys, and the left and right arrow
keys in the flankers task. Escape ends a run, keeping what was recorded.
The MMN task needs no responses, and the experimenter starts it with the
space bar.

To try a task without a participant or an EEG device:

```python
ERPCoreP3(autopilot=True, use_fullscr=False).run()
```

## Stimuli

The images, word lists, tones and video are not part of eeg-expy. The first
time a task needs them, the ERP CORE experiment pack (91 MB) is downloaded
from the [ERP CORE repository](https://github.com/lucklab/ERP_CORE) and
unpacked into `~/.eegnb/stimuli/erp_core`. To use a copy that is already on
the computer:

```python
from eegnb.experiments.erp_core import stimuli
stimuli.fetch_stimuli(pack="ERP_CORE/other/Experiment Control Files/ERP CORE (Version 11.20.18).pak")
```

## What is recorded

Every stimulus and response sends its ERP CORE event code to the EEG device,
so recordings carry the same codes as the published ERP CORE data. The codes
are listed in the docstring of each class. No codes are sent during practice.

Three files are saved next to the recording:

- `*_trials.csv`: one row per trial, with its condition, event code, onset
  time, response, accuracy and reaction time
- `*_events.csv`: every event code with the time it was sent
- `*_settings.json`: the settings of the run, including the random seed, the
  screen size and the measured refresh rate

## Comparing with the published data

`reference.py` holds, for each component, how the published data were
analysed: which event codes go into which average, the epoch and baseline, and
the electrode and time window of the measurement. The functions in
`analysis.py` apply those settings, and work on event codes alone, so the same
calls measure a component in an eeg-expy recording and in a published one:

- `preprocess`: the 0.1 Hz high-pass filter and the reference
- `make_epochs`: epochs sorted into the averages of the component
- `waveforms`: the averages and the difference wave at the measurement site
- `mean_amplitude`: their mean amplitude in the measurement window

The recordings of the 40 ERP CORE participants are
[on OSF](https://osf.io/thsqg/). They are not copied into eeg-expy:
`published.load_published` downloads the participants asked for (about 70 MB
each per component) into `~/.eegnb/erp_core_published`.

```python
from eegnb.experiments.erp_core import analysis, published

raw, events = published.load_published("P3", subject=1)
raw = analysis.preprocess(raw, "P3", resample=None)
epochs = analysis.make_epochs(raw, "P3", events=events, stimulus_delay=0.026)
waves = analysis.waveforms(epochs, "P3")
print(analysis.mean_amplitude(waves, "P3"))
```

For a recording made with eeg-expy, leave out `events` (they are read from the
stim channel) and give the display delay measured on your own equipment.

Two limits on the comparison:

- The ERP CORE analysis also corrected eye artifacts with ICA and interpolated
  bad channels. That is not done here, so values from these functions are
  close to the published ones but not the same.
- A component can only be measured the ERP CORE way with a device that has its
  measurement electrode and, for all but the N170, P9 and P10 for the
  reference. A Muse has none of them.

## Before collecting data

Three things depend on the equipment and have to be measured:

- **Display.** Stimulus sizes are in degrees of visual angle. Give the real
  width of the screen and the viewing distance (`screen_width_cm`,
  `viewing_distance_cm`), or the name of a PsychoPy monitor calibration.
- **Display delay.** A screen shows a stimulus some time after its event code
  is sent. ERP CORE measured 26 ms and moved the stimulus codes by that
  amount. `photodiode=True` flashes a square in the bottom left corner with
  each stimulus, for measuring the delay with a photosensor; pass the result
  as `stimulus_delay` in the analysis.
- **Sound.** ERP CORE played the standard tone at 80 dB SPL. Set the volume
  with a sound level meter. The delay between a tone's event code and its
  sound also depends on the sound card and should be measured.

**Cedrus XID devices (`nirsport2`) are untested.** The code that sends event
codes through a Cedrus device was changed for these tasks (codes sent as a
binary pattern on lines 1-8, with a 20 ms pulse) and has not been run on
hardware. Before relying on it, check that the recording shows the right code
for every event, including two of the same code in a row.

## Differences from the original

- Responses are on the keyboard rather than a gamepad.
- The MMN tones are the ERP CORE sound files as they are: the deviant file is
  10 dB below the standard file, the difference given in the paper. The
  Presentation pack also sets the two playback volumes 10 units apart; that
  setting is not applied here.
- The names of the target colours in the N2pc instructions are in plain text
  rather than shown in their colour.
- No event codes are sent during practice trials.

## Licence

ERP CORE is shared by its authors under CC BY-SA 4.0. The files in this
folder are adapted from the ERP CORE experiment scripts and are shared under
the same licence. Please credit: ERP CORE by Emily S. Kappenman and Steven J.
Luck.
