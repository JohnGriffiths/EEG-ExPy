"""The ERP CORE stimulus files.

The images, word lists, tones and video are not part of eeg-expy. They are
taken from the experiment pack in the ERP CORE repository
(https://github.com/lucklab/ERP_CORE), which is downloaded once and unpacked
into a local folder. The pack is licensed CC BY-SA 4.0 by its authors.
"""

import hashlib
import os
import re
import shutil
import zipfile
from pathlib import Path

import requests

from eegnb import DATA_DIR

# Pinned to one commit of the ERP CORE repository, so the stimuli cannot change.
PACK_URL = (
    "https://github.com/lucklab/ERP_CORE/raw/c18b43d70d791ca914d90410afe4ff06d6f7f429/"
    "other/Experiment%20Control%20Files/ERP%20CORE%20(Version%2011.20.18).pak"
)
PACK_SHA256 = "f96f273409e65c47fd0075244cbea723177449a879784b82c974b46d7f203365"

STIMULI_DIR = Path(DATA_DIR).parent / "stimuli" / "erp_core"

# Folder in the pack -> folder under STIMULI_DIR
_FOLDERS = {
    "Face Perception N170/Stimuli/faces": "n170/faces",
    "Face Perception N170/Stimuli/cars": "n170/cars",
    "Face Perception N170/Stimuli/faces scrambled": "n170/scrambled_faces",
    "Face Perception N170/Stimuli/cars scrambled": "n170/scrambled_cars",
    "Word Pair Judgment N400/Stimuli": "n400",
    "Passive Auditory Oddball MMN/Stimuli": "mmn",
}
_COMPLETE = ".complete"


def _sha256(path):
    digest = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _download(url, path):
    print("Downloading the ERP CORE experiment pack (91 MB) from %s" % url)
    with requests.get(url, stream=True, timeout=60) as response:
        response.raise_for_status()
        with open(path, "wb") as f:
            for chunk in response.iter_content(1 << 20):
                f.write(chunk)


def _unpack(pack, folder):
    with zipfile.ZipFile(pack) as archive:
        for member in archive.infolist():
            if member.is_dir():
                continue
            # Drop the top-level "ERP CORE (Version ...)" folder of the pack.
            source, name = os.path.split(member.filename.split("/", 1)[-1])
            if source not in _FOLDERS or name == "Stimuli go here.txt":
                continue
            target = Path(folder) / _FOLDERS[source] / name
            target.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(member) as src, open(target, "wb") as dst:
                shutil.copyfileobj(src, dst)


def fetch_stimuli(pack=None, folder=None):
    """Return the folder holding the ERP CORE stimuli, fetching them if needed.

    pack: path of an ERP CORE experiment pack ("ERP CORE (Version 11.20.18).pak")
        that is already on this computer, for example in a clone of the
        ERP CORE repository. By default the pack is downloaded.
    folder: where to keep the stimuli. Default: ~/.eegnb/stimuli/erp_core
    """
    folder = Path(folder) if folder else STIMULI_DIR
    if (folder / _COMPLETE).exists():
        return folder
    folder.mkdir(parents=True, exist_ok=True)
    downloaded = folder / "erp_core.pak"
    try:
        if pack is None:
            _download(PACK_URL, downloaded)
            pack = downloaded
        if _sha256(pack) != PACK_SHA256:
            raise RuntimeError(
                "%s is not the ERP CORE experiment pack version 11.20.18 "
                "(its checksum does not match)." % pack
            )
        _unpack(pack, folder)
    finally:
        if downloaded.exists():
            downloaded.unlink()
    (folder / _COMPLETE).touch()
    return folder


def n170_images(folder=None):
    """Image files of the N170 task, per condition, in event-code order.

    In each condition the first 40 files are the main images (in the order
    that fixes their event codes) and the last 3 are the practice images.
    """
    folder = fetch_stimuli(folder=folder) / "n170"
    number = lambda path: int(re.findall(r"(\d+)\.bmp$", path.name)[0])
    conditions = {"face": "faces", "car": "cars",
                  "scrambled_face": "scrambled_faces", "scrambled_car": "scrambled_cars"}
    return {condition: sorted((folder / name).glob("*.bmp"), key=number)
            for condition, name in conditions.items()}


def n400_word_list_files(folder=None):
    folder = fetch_stimuli(folder=folder) / "n400"
    return {name: folder / ("N400_stimuli_%s_English.txt" % name)
            for name in ("list1", "list2", "practice")}


def mmn_sounds(folder=None):
    """Paths of the standard and deviant tone files."""
    folder = fetch_stimuli(folder=folder) / "mmn"
    return folder / "standard_stereo.wav", folder / "deviant_stereo.wav"


def mmn_video(folder=None):
    """Path of the silent video shown during the MMN task."""
    return fetch_stimuli(folder=folder) / "mmn" / "video.avi"
