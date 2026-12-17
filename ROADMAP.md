# Development roadmap

A running list of things worth doing in eeg-expy that nobody has got to yet:
follow-ups from finished work, known gaps, and ideas that came up along the
way. It is a place to park them so they are not lost, not a commitment or a
schedule.

How to use it:

- Add an item under the area it belongs to (add a new heading if there is none).
- Say what is needed and why in a line or two, enough for someone else to pick
  it up. Note what it depends on (a device, a decision) if anything.
- Mark an item **[decision]** if it needs someone to choose before work can start,
  and **[hardware]** if it can only be done with equipment connected.
- When an item is done, delete it. If it becomes a GitHub issue, link the issue.

## ERP CORE experiments

The six ERP CORE tasks and the helpers for comparing recordings with the
published ERP CORE data are in `eegnb/experiments/erp_core` (see the README
there). Added December 2026.

### Before any data collection

- **[hardware] Run every task on a real screen, with real sound and an EEG
  device.** So far the tasks have only been run against a simulated display
  and clock. Drawing, the MMN tones and video, and event codes arriving at a
  device are all unverified. Expect the first real run to turn up problems.
- **[hardware] Measure the display delay** with a photosensor (`photodiode=True`)
  on the display that will be used. ERP CORE measured 26 ms on theirs; the
  value goes into the analysis as `stimulus_delay`.
- **[hardware] Calibrate the MMN tones** with a sound level meter (standard
  80 dB SPL), and measure the delay between a tone's event code and its sound.
  The original Presentation pack also sets playback volumes, which the port
  does not apply; check the deviant comes out 10 dB below the standard.
- **[hardware] Test the Cedrus XID marker changes** in `eegnb/devices/eeg.py`
  (marked `UNTESTED ON HARDWARE` there). Check that the recorder shows the
  right value for each code rather than separate lines, that two identical
  codes half a second apart show as two events, that a 20 ms pulse
  (`XID_PULSE_MS`) is registered, and that the existing NIRSport2 workflow
  still works.
- **[decision] Licence.** ERP CORE is CC BY-SA 4.0 (share-alike) and eeg-expy
  is BSD-3. The `erp_core` folder is marked CC BY-SA in its README. Decide
  whether that is acceptable in this repository, or whether the port should
  live elsewhere.

### Comparison with the published data

- **[decision] Choose the recording device for the comparison.** A component
  can only be measured the ERP CORE way with its measurement electrode (PO8,
  FCz, PO7/PO8, CPz, Pz, C3/C4) and, for all but the N170, P9 and P10 for the
  reference. A Muse has none of these. The rest of this section depends on
  the choice.
- **Artifact handling.** ERP CORE corrected eye artifacts with ICA and
  interpolated bad channels; `analysis.preprocess` does neither, and values
  from the published data come out inflated in some participants (probably
  blinks). Either add ICA-based correction, which needs enough channels, or
  settle on one simpler pipeline (for example amplitude rejection) and apply
  it to both datasets.
- **Put a real eeg-expy recording through the analysis helpers.** They have
  been run on published recordings and on made-up data, not yet on a file
  recorded with eeg-expy (channel names, units and the stim channel differ
  by device).
- **Check the helpers against the published per-participant values.** Signs
  and rough sizes were checked for P3, N2pc and ERN in a few participants.
  The N170, MMN, N400 and LRP recordings have not been downloaded or measured.
- **Comparison report.** Once the above are settled: grand averages and mean
  amplitudes for eeg-expy recordings beside the published ones, per component,
  as a function and a docs example.

### Smaller items

- Gamepad responses, as in the original (the port uses the arrow keys).
- Show the target colour names in the N2pc instructions in their colour.
- Send event codes during practice trials, as an option, for checking a setup.
- Add `examples/erp_core` to the ordering of the docs gallery in `doc/conf.py`.
