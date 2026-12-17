"""The fetching of the published ERP CORE recordings, against a stand-in for OSF,
and the ERP measures, on made-up recordings."""

import hashlib

import numpy as np
import pytest

from eegnb.experiments.erp_core import analysis, published

mne = pytest.importorskip("mne")


class FakeOSF:
    """Answers the requests of ``published`` from a tree of folders and files."""

    def __init__(self, tree):
        self.tree = tree
        self.downloads = []

    def _entry(self, path, value):
        name = path.rsplit("/", 1)[-1]
        if isinstance(value, dict):
            return dict(attributes=dict(kind="folder", name=name),
                        relationships=dict(files=dict(links=dict(related=dict(href="list:" + path)))))
        return dict(attributes=dict(kind="file", name=name,
                                    extra=dict(hashes=dict(sha256=hashlib.sha256(value).hexdigest()))),
                    links=dict(download="file:" + path))

    def _find(self, path):
        node = self.tree
        for part in [p for p in path.split("/") if p]:
            node = node[part]
        return node

    def get(self, url, params=None, stream=False, timeout=None):
        osf = self

        class Response:
            def raise_for_status(self):
                pass

            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def json(self):
                path = "" if url.startswith("https://") else url[len("list:"):]
                entries = [osf._entry(path + "/" + name, value)
                           for name, value in osf._find(path).items()]
                # two pages, to exercise the paging
                if params is not None and len(entries) > 1:
                    return dict(data=entries[:1], links=dict(next="rest:" + path))
                return dict(data=entries, links=dict(next=None))

            def iter_content(self, size):
                osf.downloads.append(url)
                yield osf._find(url[len("file:"):])

        if url.startswith("rest:"):
            path = url[len("rest:"):]
            response = Response()
            entries = [osf._entry(path + "/" + name, value)
                       for name, value in osf._find(path).items()][1:]
            response.json = lambda: dict(data=entries, links=dict(next=None))
            return response
        return Response()


@pytest.fixture
def osf(monkeypatch):
    def subject(label):
        return {"eeg": {label + "_task-P3_eeg.set": b"set " + label.encode(),
                        label + "_task-P3_events.tsv": b"events"}}

    osf = FakeOSF({
        "P3 All Data and Scripts": {"big.zip": b"not wanted"},
        "P3 Raw Data BIDS-Compatible": {"README.txt": b"readme", "sub-001": subject("sub-001"),
                                        "sub-002": subject("sub-002"),
                                        "sub-003": subject("sub-003")},
    })
    monkeypatch.setattr(published.requests, "get", osf.get)
    return osf


def test_fetch_published_gets_only_the_subjects_asked_for(osf, tmp_path):
    dataset = published.fetch_published("P3", [2], folder=tmp_path)
    files = sorted(str(p.relative_to(dataset)) for p in dataset.rglob("*") if p.is_file())
    assert files == ["README.txt", "sub-002/.complete", "sub-002/eeg/sub-002_task-P3_eeg.set",
                     "sub-002/eeg/sub-002_task-P3_events.tsv"]
    assert (dataset / "sub-002/eeg/sub-002_task-P3_eeg.set").read_bytes() == b"set sub-002"


def test_fetch_published_does_not_download_twice(osf, tmp_path):
    published.fetch_published("P3", [1], folder=tmp_path)
    first = len(osf.downloads)
    published.fetch_published("P3", [1], folder=tmp_path)
    assert len(osf.downloads) == first
    published.fetch_published("P3", [1, 3], folder=tmp_path)
    assert len(osf.downloads) == first + 2      # the two files of sub-003 only


def test_fetch_published_checks_what_it_downloads(osf, tmp_path, monkeypatch):
    monkeypatch.setattr(published, "_sha256", lambda path: "something else")
    with pytest.raises(RuntimeError, match="checksum"):
        published.fetch_published("P3", [1], folder=tmp_path)
    assert not list(tmp_path.rglob("*.set")) and not list(tmp_path.rglob("*.part"))


def test_fetch_published_reports_an_unknown_subject(osf, tmp_path):
    with pytest.raises(RuntimeError, match="sub-041"):
        published.fetch_published("P3", [41], folder=tmp_path)


# ERP measures ------------------------------------------------------------------

def _recording(channels, events, effects, sfreq=250, seconds=60):
    """A recording that is flat except for a step of effects[code][channel]
    microvolts from 0.2 to 0.7 s after each event with that code."""
    data = np.zeros((len(channels), sfreq * seconds))
    for time, code in events:
        start = int((time + 0.2) * sfreq)
        for channel, size in effects.get(code, {}).items():
            data[channels.index(channel), start:start + sfreq // 2] += size * 1e-6
    raw = mne.io.RawArray(data, mne.create_info(channels, sfreq, "eeg"), verbose=False)
    array = np.array([[int(round(t * sfreq)), 0, code] for t, code in events])
    return raw, array


def test_waveforms_and_mean_amplitude():
    events = []
    for trial in range(10):
        code = 11 if trial % 2 else 12
        events += [(3 + 5 * trial, code), (3.5 + 5 * trial, 201)]
    raw, events = _recording(["Pz"], events, {11: {"Pz": 10}, 12: {"Pz": 4}})
    epochs = analysis.make_epochs(raw, "P3", events=events, verbose=False)
    waves = analysis.waveforms(epochs, "P3")
    assert list(waves.columns) == ["rare", "frequent", "difference"]
    amplitudes = analysis.mean_amplitude(waves, "P3")     # window 0.3 to 0.6 s
    assert np.allclose(amplitudes[["rare", "frequent", "difference"]], [10, 4, 6])
    assert np.allclose(waves.loc[waves.index < 0.19, "rare"], 0)


def test_lateralised_waveforms_are_contralateral_minus_ipsilateral():
    events = []
    for trial in range(10):
        code = 111 if trial % 2 else 121       # blue target on the left, or on the right
        events += [(3 + 5 * trial, code), (3.5 + 5 * trial, 201)]
    # 3 uV at the electrode opposite the target, 1 uV on the same side
    effects = {111: {"PO8": 3, "PO7": 1}, 121: {"PO7": 3, "PO8": 1}}
    raw, events = _recording(["PO7", "PO8"], events, effects)
    epochs = analysis.make_epochs(raw, "N2pc", events=events, verbose=False)
    amplitudes = analysis.mean_amplitude(analysis.waveforms(epochs, "N2pc"), "N2pc")
    assert np.allclose(amplitudes[["contralateral", "ipsilateral", "difference"]], [3, 1, 2])


def test_preprocess_references_to_the_mastoid_sites():
    rng = np.random.default_rng(0)
    data = rng.normal(size=(4, 5000)) * 1e-6
    raw = mne.io.RawArray(data, mne.create_info(["Pz", "P9", "P10", "FCz"], 500, "eeg"),
                          verbose=False)
    clean = analysis.preprocess(raw, "P3")
    assert clean.info["sfreq"] == 256 and raw.info["sfreq"] == 500      # the original is kept
    assert np.allclose(clean.get_data(["P9"]) + clean.get_data(["P10"]), 0, atol=1e-12)
    average = analysis.preprocess(raw, "N170", resample=None)
    assert np.allclose(average.get_data().sum(axis=0), 0, atol=1e-12)
