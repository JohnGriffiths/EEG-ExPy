"""
ERP CORE published data
===============================

This example downloads published ERP CORE recordings and measures a component
from them, with the settings of the ERP CORE analysis. The same calls measure
the component in a recording made with eeg-expy, so the two can be compared.

"""

###################################################################################################
# Setup
# ---------------------
#
import matplotlib.pyplot as plt
import pandas as pd

from eegnb.experiments.erp_core import analysis, published
from eegnb.experiments.erp_core.reference import ERP_CORE_REFERENCE, PREPROCESSING

component = "P3"
subjects = [1, 2, 3]   # of the 40 published participants

###################################################################################################
# Measure the component in each participant
# ----------------------------------------------
#
# The recordings are downloaded from the Open Science Framework the first
# time, at about 70 MB per participant.
#
# The ERP CORE analysis also corrected eye artifacts with ICA and interpolated
# bad channels, which is not done here, so the values are close to the
# published ones but not the same.
waves = {}
for subject in subjects:
    raw, events = published.load_published(component, subject)
    raw = analysis.preprocess(raw, component, resample=None)
    epochs = analysis.make_epochs(raw, component, events=events,
                                  stimulus_delay=PREPROCESSING["stimulus_delay"])
    waves[subject] = analysis.waveforms(epochs, component)

amplitudes = pd.DataFrame({subject: analysis.mean_amplitude(w, component)
                           for subject, w in waves.items()}).T
print(amplitudes)

###################################################################################################
# Plot the average waveforms
# ----------------------------------------------
#
grand_average = sum(waves.values()) / len(waves)
ax = grand_average.plot()
ax.axvspan(*ERP_CORE_REFERENCE[component]["window"], color="0.9")
ax.set(xlabel="Time (s)", ylabel="Amplitude (µV)",
       title="%s at %s" % (component, "/".join(ERP_CORE_REFERENCE[component]["electrodes"])))
plt.show()
