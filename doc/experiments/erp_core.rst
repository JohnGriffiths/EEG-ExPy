********************************
_
*********************************

ERP CORE
=========================================================

The `ERP CORE <https://erpinfo.org/erp-core>`_ (Kappenman, Farrens, Zhang, Stewart & Luck, 2021) is a set of six short tasks that between them elicit seven widely studied ERP components, published together with recordings from 40 participants and the scripts used to analyse them. eeg-expy includes ports of all six tasks:

- Face perception (N170)
- Passive auditory oddball (MMN)
- Simple visual search (N2pc)
- Word pair judgement (N400)
- Active visual oddball (P3)
- Flankers (ERN and LRP)

The tasks send the same event codes as the published ERP CORE recordings, so data collected with eeg-expy can be analysed in the same way and compared with them.

Each task runs through its whole list of trials. For example, to run the P3 task::

    from eegnb import generate_save_fn
    from eegnb.devices.eeg import EEG
    from eegnb.experiments.erp_core import ERPCoreP3

    eeg = EEG(device="cyton")
    save_fn = generate_save_fn("cyton", "erpcore-P3", subject_id=1, session_nb=1)
    ERPCoreP3(eeg=eeg, save_fn=save_fn, screen_width_cm=53, viewing_distance_cm=100).run()

The stimuli are downloaded from the `ERP CORE repository <https://github.com/lucklab/ERP_CORE>`_ the first time they are needed.

The README in ``eegnb/experiments/erp_core`` describes the tasks, the event codes, the files that are saved, what has to be measured on your own equipment before collecting data, and the helpers for analysing recordings the way the published data were analysed.
