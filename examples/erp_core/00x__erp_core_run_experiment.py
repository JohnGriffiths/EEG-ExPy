"""
ERP CORE run experiment
===============================

This example runs one of the six ERP CORE tasks while recording EEG.

The tasks are ``ERPCoreN170``, ``ERPCoreMMN``, ``ERPCoreN2pc``, ``ERPCoreN400``,
``ERPCoreP3`` and ``ERPCoreFlankers``. Each runs through its whole list of
trials, so there is no recording duration to set.

"""

###################################################################################################
# Setup
# ---------------------
#
# Imports
from eegnb import generate_save_fn
from eegnb.devices.eeg import EEG
from eegnb.experiments.erp_core import ERPCoreP3

# Define some variables
board_name = "muse2"
experiment = "erpcore-P3"
subject_id = 0
session_nb = 0

###################################################################################################
# Initiate EEG device
# ---------------------
#
# Start EEG device
eeg_device = EEG(device=board_name)

# Create save file name
save_fn = generate_save_fn(board_name, experiment, subject_id, session_nb)
print(save_fn)

###################################################################################################
# Run experiment
# ---------------------
#
# Stimulus sizes are in degrees of visual angle, so describe the display:
# the width of the screen and how far the participant sits from it.
#
# The first run downloads the ERP CORE stimuli.
p3 = ERPCoreP3(eeg=eeg_device, save_fn=save_fn, screen_width_cm=53, viewing_distance_cm=100)
p3.run()
