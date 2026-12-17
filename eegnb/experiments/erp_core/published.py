"""The published ERP CORE recordings.

The recordings of the 40 ERP CORE participants are on the Open Science
Framework (https://osf.io/thsqg/), one BIDS dataset per component. They are
not part of eeg-expy: ``fetch_published`` downloads the participants asked for
into a local folder, and ``load_published`` reads one of them.

The data are licensed CC BY-SA 4.0 by their authors.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import requests

from eegnb import DATA_DIR

from .stimuli import _sha256

PUBLISHED_DIR = Path(DATA_DIR).parent / "erp_core_published"

# OSF project of each component. The flankers recordings are published twice,
# as the ERN and as the LRP dataset.
OSF_NODES = {"N170": "pfde9", "MMN": "5q4xs", "N2pc": "yefrq", "N400": "29xpq", "P3": "etdkz",
             "LRP": "28e6c", "ERN": "q6gwp"}
N_SUBJECTS = 40

_API = "https://api.osf.io/v2/nodes/%s/files/osfstorage/"
_BIDS_FOLDER = "Raw Data BIDS-Compatible"
_COMPLETE = ".complete"


def _listing(url):
    """Entries of an OSF folder, over all pages of the listing."""
    entries = []
    while url:
        response = requests.get(url, params={"page[size]": 100}, timeout=60)
        response.raise_for_status()
        page = response.json()
        entries += page["data"]
        url = page["links"].get("next")
    return entries


def _children(entry):
    return _listing(entry["relationships"]["files"]["links"]["related"]["href"])


def _is_folder(entry):
    return entry["attributes"]["kind"] == "folder"


def _fetch_file(entry, path):
    """Download one file, unless it is already there, and check it."""
    sha256 = entry["attributes"]["extra"]["hashes"]["sha256"]
    if path.exists() and _sha256(path) == sha256:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    part = path.with_name(path.name + ".part")
    with requests.get(entry["links"]["download"], stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(part, "wb") as f:
            for chunk in response.iter_content(1 << 20):
                f.write(chunk)
    if _sha256(part) != sha256:
        part.unlink()
        raise RuntimeError("%s did not download correctly (checksum mismatch)" % path.name)
    part.replace(path)


def _subject_label(subject):
    return "sub-%03d" % subject


def fetch_published(component, subjects=None, folder=None):
    """Download published ERP CORE recordings, and return their folder.

    component: "N170", "MMN", "N2pc", "N400", "P3", "LRP" or "ERN".
    subjects: participant numbers, 1 to 40. By default all 40, which is
        2 to 5 GB depending on the component.
    folder: where to keep the data. By default ``PUBLISHED_DIR``.

    Files that are already there are not downloaded again. Returns the folder
    of the component's BIDS dataset.
    """
    subjects = list(range(1, N_SUBJECTS + 1)) if subjects is None else list(subjects)
    wanted = {_subject_label(subject) for subject in subjects}
    dataset = Path(folder or PUBLISHED_DIR) / component
    if all((dataset / label / _COMPLETE).exists() for label in wanted):
        return dataset

    top = [entry for entry in _listing(_API % OSF_NODES[component])
           if entry["attributes"]["name"].endswith(_BIDS_FOLDER)]
    if len(top) != 1:
        raise RuntimeError("Could not find the %s recordings on OSF" % component)
    for entry in _children(top[0]):
        name = entry["attributes"]["name"]
        if not _is_folder(entry):
            _fetch_file(entry, dataset / name)  # description of the dataset
        elif name in wanted and not (dataset / name / _COMPLETE).exists():
            print("Downloading the ERP CORE %s recording of %s" % (component, name))
            for session in _children(entry):
                for file in _children(session):
                    _fetch_file(file, dataset / name / session["attributes"]["name"]
                                / file["attributes"]["name"])
            (dataset / name / _COMPLETE).touch()
    missing = sorted(label for label in wanted if not (dataset / label / _COMPLETE).exists())
    if missing:
        raise RuntimeError("Not among the %s recordings on OSF: %s" % (component, missing))
    return dataset


def load_published(component, subject, folder=None):
    """Read one published recording, downloading it if need be.

    Returns (raw, events): the recording as an MNE Raw object, as published
    (unfiltered, single-ended), and its events as an MNE events array holding
    the ERP CORE event codes, ready for ``analysis.make_epochs``.
    """
    import mne

    dataset = fetch_published(component, [subject], folder)
    label = _subject_label(subject)
    stem = dataset / label / "eeg" / ("%s_task-%s" % (label, component))
    raw = mne.io.read_raw_eeglab("%s_eeg.set" % stem, preload=True, verbose=False)
    channels = pd.read_csv("%s_channels.tsv" % stem, sep="\t")
    raw.set_channel_types({name: "eog" for name, kind in zip(channels["name"], channels["type"])
                           if kind != "EEG" and name in raw.ch_names})
    table = pd.read_csv("%s_events.tsv" % stem, sep="\t")
    samples = np.round(table["onset"] * raw.info["sfreq"]).astype(int)
    events = np.column_stack([samples, np.zeros(len(table), dtype=int),
                              table["value"].astype(int)])
    return raw, events
