"""Sorting events into the ERP CORE bins, and epoching by them.

The rules are those in ``reference.ERP_CORE_REFERENCE``. They work on event
codes alone, so they apply equally to recordings made with eeg-expy and to the
published ERP CORE recordings.
"""

import numpy as np

from .reference import ERP_CORE_REFERENCE, PREPROCESSING


def _neighbour_ok(events, i, step, rule, sfreq):
    """Is the event before (step -1) or after (step +1) event i allowed by rule?"""
    if rule is None:
        return True
    codes, start, end = rule
    j = i + step
    if j < 0 or j >= len(events) or events[j, 2] not in codes:
        return False
    if start is None:
        return True
    gap = abs(events[j, 0] - events[i, 0]) / sfreq
    return start <= gap <= end


def assign_bins(events, sfreq, component, stimulus_delay=0.0):
    """Select the time-locking events of an ERP CORE component.

    events: MNE events array (sample, 0, event code), in time order.
    sfreq: sampling rate of the recording.
    component: "N170", "MMN", "N2pc", "N400", "P3", "LRP" or "ERN".
    stimulus_delay: seconds between a stimulus code and the stimulus actually
        appearing on the display. Stimulus codes are moved later by this much
        before the bins are assigned, as in the ERP CORE analysis (where it
        was 0.026). Response codes are not moved.

    Returns (events, event_id): the time-locking events with the event code
    replaced by a bin number, and the dict of bin name -> bin number.
    """
    spec = ERP_CORE_REFERENCE[component]
    events = np.array(events, dtype=int)
    if stimulus_delay:
        # Responses are the codes above 100 in the flankers task, and 201 and
        # 202 in the others. (In the N400 and N2pc tasks the stimulus codes
        # also run above 100.)
        if spec["task"] == "erpcore-flankers":
            is_stimulus = events[:, 2] < 100
        else:
            is_stimulus = ~np.isin(events[:, 2], [201, 202])
        events[is_stimulus, 0] += int(round(stimulus_delay * sfreq))
        events = events[np.argsort(events[:, 0], kind="stable")]

    event_id = {name: number for number, name in enumerate(spec["bins"], start=1)}
    selected = []
    for i, (sample, _, code) in enumerate(events):
        for name, rule in spec["bins"].items():
            if (code in rule["codes"]
                    and _neighbour_ok(events, i, -1, rule.get("before"), sfreq)
                    and _neighbour_ok(events, i, +1, rule.get("after"), sfreq)):
                selected.append([sample, 0, event_id[name]])
    return np.array(selected, dtype=int).reshape(-1, 3), event_id


def preprocess(raw, component, resample=PREPROCESSING["resample"]):
    """Filter and re-reference a recording as in the ERP CORE analysis.

    Applies the 0.1 Hz high-pass filter and the reference of the component
    (the average of P9 and P10, or for the N170 the average of all scalp
    electrodes), and resamples. Works on a copy. Resampling changes the sample
    numbers, so pass events to ``make_epochs`` from the stim channel of the
    returned recording, or use ``resample=None`` and events found beforehand.

    The ERP CORE analysis also corrected eye artifacts with ICA and
    interpolated bad channels. That is not done here.
    """
    raw = raw.copy().load_data()
    raw.filter(PREPROCESSING["highpass"], None, method="iir", phase="zero",
               iir_params=dict(order=2, ftype="butter"), verbose=False)
    if ERP_CORE_REFERENCE[component]["reference"] == "average":
        raw.set_eeg_reference("average", verbose=False)
    else:
        raw.set_eeg_reference(["P9", "P10"], verbose=False)
    if resample:
        raw.resample(resample, verbose=False)
    return raw


def make_epochs(raw, component, stimulus_delay=0.0, stim_channel="stim", events=None, **kwargs):
    """Epoch a recording by the bins of an ERP CORE component.

    The epoch limits and baseline are those of the ERP CORE analysis. Other
    keyword arguments go to ``mne.Epochs``. Filtering, re-referencing and
    artifact handling are left to the caller.

    events: MNE events array holding the ERP CORE event codes. By default the
        events are read from the stim channel.
    """
    import mne

    spec = ERP_CORE_REFERENCE[component]
    if events is None:
        events = mne.find_events(raw, stim_channel=stim_channel, shortest_event=1,
                                 verbose=False)
    events, event_id = assign_bins(events, raw.info["sfreq"], component, stimulus_delay)
    present = {name: number for name, number in event_id.items() if number in events[:, 2]}
    tmin, tmax = spec["epoch"]
    return mne.Epochs(raw, events, present, tmin=tmin, tmax=tmax, baseline=spec["baseline"],
                      preload=True, **kwargs)


def waveforms(epochs, component):
    """Average the epochs of a component into its ERP waveforms.

    Returns a DataFrame indexed by time in seconds, in microvolts at the
    measurement site of the component: one column per bin, and "difference",
    the difference wave the component is measured from.

    For the lateralised components (N2pc, LRP) the columns are instead
    "contralateral" and "ipsilateral", each the average over the two sides,
    and "difference" is contralateral minus ipsilateral.
    """
    import pandas as pd

    spec = ERP_CORE_REFERENCE[component]
    first, second = spec["contrast"]

    def average(name, electrode):
        return epochs[name].average(picks=[electrode]).data[0] * 1e6

    if len(spec["electrodes"]) == 2:
        # first bin: left target or response; second bin: right
        left, right = spec["electrodes"]
        waves = {
            "contralateral": (average(first, right) + average(second, left)) / 2,
            "ipsilateral": (average(first, left) + average(second, right)) / 2,
        }
        waves["difference"] = waves["contralateral"] - waves["ipsilateral"]
    else:
        electrode = spec["electrodes"][0]
        waves = {name: average(name, electrode) for name in spec["bins"] if name in epochs.event_id}
        waves["difference"] = waves[first] - waves[second]
    return pd.DataFrame(waves, index=pd.Index(epochs.times, name="time"))


def mean_amplitude(waves, component):
    """Mean amplitude of each waveform in the measurement window of the
    component, in microvolts. The ERP CORE measure is that of "difference"."""
    start, end = ERP_CORE_REFERENCE[component]["window"]
    return waves[(waves.index >= start) & (waves.index <= end)].mean()
