"""How the published ERP CORE data were analysed, one entry per component.

The values are taken from the ERPLAB scripts and bin descriptor files in the
ERP CORE repository (https://github.com/lucklab/ERP_CORE). They define which
events go into which average, and where and when each component is measured,
so that recordings made with eeg-expy can be analysed the same way and set
against the published recordings (https://osf.io/thsqg/).

Fields of each entry
--------------------
task            key of the eeg-expy experiment that elicits the component
time_locked     "stimulus" or "response"
epoch           (start, end) of the epoch in seconds
baseline        (start, end) of the baseline in seconds
window          (start, end) of the mean amplitude measurement in seconds
electrodes      measurement site. For the lateralised components (N2pc, LRP)
                this is the left/right pair.
reference       "average" or "P9/P10"
bins            name -> rule that selects the time-locking events:
                  codes     event codes of the time-locking event
                  after     (codes, start, end): the next event must be one of
                            these codes, start to end seconds later
                  before    (codes, start, end): the previous event must be one
                            of these codes, start to end seconds earlier.
                            (codes, None, None) puts no limit on the time.
contrast        (bin, bin): the difference wave is the first minus the second.
                For the lateralised components the bins are left and right
                targets or responses, and the difference wave is
                contralateral minus ipsilateral.
"""

from .designs import RESPONSE_CORRECT

# Preprocessing applied to every component.
PREPROCESSING = dict(
    # Stimulus codes were moved later by the delay of the LCD monitor,
    # measured with a photosensor. Measure this for your own display.
    stimulus_delay=0.026,
    resample=256,
    highpass=0.1,  # Hz, non-causal Butterworth, 12 dB/octave
)

DATA_URL = "https://osf.io/thsqg/"

# The 30 scalp electrodes of the published recordings (Biosemi ActiveTwo).
ELECTRODES = [
    "FP1", "F3", "F7", "FC3", "C3", "C5", "P3", "P7", "P9", "PO7", "PO3", "O1", "Oz", "Pz", "CPz",
    "FP2", "Fz", "F4", "F8", "FC4", "FCz", "Cz", "C4", "C6", "P4", "P8", "P10", "PO8", "PO4", "O2",
]

_P3_TARGETS = [11, 22, 33, 44, 55]
_P3_NONTARGETS = [10 * t + s for t in range(1, 6) for s in range(1, 6) if t != s]


def _correct(start, end):
    return ([RESPONSE_CORRECT], start, end)


ERP_CORE_REFERENCE = {
    "N170": dict(
        task="erpcore-N170",
        time_locked="stimulus",
        epoch=(-0.2, 0.8),
        baseline=(-0.2, 0.0),
        window=(0.110, 0.150),
        electrodes=["PO8"],
        reference="average",
        bins={
            "faces": dict(codes=list(range(1, 41)), after=_correct(0.2, 1.0)),
            "cars": dict(codes=list(range(41, 81)), after=_correct(0.2, 1.0)),
            "scrambled_faces": dict(codes=list(range(101, 141)), after=_correct(0.2, 1.0)),
            "scrambled_cars": dict(codes=list(range(141, 181)), after=_correct(0.2, 1.0)),
        },
        contrast=("faces", "cars"),
    ),
    "MMN": dict(
        task="erpcore-MMN",
        time_locked="stimulus",
        epoch=(-0.2, 0.8),
        baseline=(-0.2, 0.0),
        window=(0.125, 0.225),
        electrodes=["FCz"],
        reference="P9/P10",
        bins={
            "deviants": dict(codes=[70]),
            # Standards that follow another standard.
            "standards": dict(codes=[80], before=([80], None, None)),
        },
        contrast=("deviants", "standards"),
    ),
    "N2pc": dict(
        task="erpcore-N2pc",
        time_locked="stimulus",
        epoch=(-0.2, 0.8),
        baseline=(-0.2, 0.0),
        window=(0.200, 0.275),
        electrodes=["PO7", "PO8"],
        reference="P9/P10",
        bins={
            "left_target": dict(codes=[111, 112, 211, 212], after=_correct(0.2, 1.0)),
            "right_target": dict(codes=[121, 122, 221, 222], after=_correct(0.2, 1.0)),
        },
        contrast=("left_target", "right_target"),
    ),
    "N400": dict(
        task="erpcore-N400",
        time_locked="stimulus",
        epoch=(-0.2, 0.8),
        baseline=(-0.2, 0.0),
        window=(0.300, 0.500),
        electrodes=["CPz"],
        reference="P9/P10",
        bins={
            "unrelated": dict(codes=[221, 222], after=_correct(0.2, 1.5)),
            "related": dict(codes=[211, 212], after=_correct(0.2, 1.5)),
        },
        contrast=("unrelated", "related"),
    ),
    "P3": dict(
        task="erpcore-P3",
        time_locked="stimulus",
        epoch=(-0.2, 0.8),
        baseline=(-0.2, 0.0),
        window=(0.300, 0.600),
        electrodes=["Pz"],
        reference="P9/P10",
        bins={
            "rare": dict(codes=_P3_TARGETS, after=_correct(0.2, 1.0)),
            "frequent": dict(codes=_P3_NONTARGETS, after=_correct(0.2, 1.0)),
        },
        contrast=("rare", "frequent"),
    ),
    "LRP": dict(
        task="erpcore-flankers",
        time_locked="response",
        epoch=(-0.8, 0.2),
        baseline=(-0.8, -0.6),
        window=(-0.100, 0.0),
        electrodes=["C3", "C4"],
        reference="P9/P10",
        bins={
            # Correct responses only.
            "left_response": dict(codes=[111, 121], before=([11, 21], 0.2, 1.0)),
            "right_response": dict(codes=[212, 222], before=([12, 22], 0.2, 1.0)),
        },
        contrast=("left_response", "right_response"),
    ),
    "ERN": dict(
        task="erpcore-flankers",
        time_locked="response",
        epoch=(-0.6, 0.4),
        baseline=(-0.4, -0.2),
        window=(0.0, 0.100),
        electrodes=["FCz"],
        reference="P9/P10",
        bins={
            "incorrect": dict(codes=[211, 112, 221, 122], before=([11, 12, 21, 22], 0.2, 1.0)),
            "correct": dict(codes=[111, 212, 121, 222], before=([11, 12, 21, 22], 0.2, 1.0)),
        },
        contrast=("incorrect", "correct"),
    ),
}
