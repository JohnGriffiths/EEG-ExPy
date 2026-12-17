import zipfile

import numpy as np
import pytest

from eegnb.experiments.erp_core import analysis, designs, stimuli
from eegnb.experiments.erp_core.reference import ERP_CORE_REFERENCE

from erp_core_fixtures import erp_core_stimuli  # noqa: F401


def _isis_within(trials, low, high, column="isi"):
    return trials[column].between(low, high).all()


def test_p3_design():
    trials = designs.p3_design(seed=1)
    assert len(trials) == 200
    for _, block in trials.groupby("block"):
        target = block["target_letter"].iloc[0]
        counts = block["letter"].value_counts()
        assert len(block) == 40 and (counts == 8).all() and len(counts) == 5
        assert (block["stim_type"] == "target").sum() == 8
        assert ((block["letter"] == target) == (block["stim_type"] == "target")).all()
    assert sorted(trials["target_letter"].unique()) == designs.P3_LETTERS
    targets = trials[trials["stim_type"] == "target"]
    assert set(targets["event_code"]) == {11, 22, 33, 44, 55}
    assert set(trials["event_code"]) == {10 * t + s for t in range(1, 6) for s in range(1, 6)}
    assert (targets["correct_button"] == 1).all()
    assert (trials[trials["stim_type"] == "nontarget"]["correct_button"] == 2).all()
    assert _isis_within(trials, 1.2, 1.4)


def test_response_mapping_swaps_the_buttons():
    one = designs.p3_design(seed=3, response_mapping=1)
    two = designs.p3_design(seed=3, response_mapping=2)
    assert (one["correct_button"] + two["correct_button"] == 3).all()


def test_same_seed_gives_same_design():
    assert designs.flankers_design(seed=5).equals(designs.flankers_design(seed=5))
    assert not designs.flankers_design(seed=5).equals(designs.flankers_design(seed=6))


def test_p3_practice_has_two_targets():
    practice = designs.p3_practice(seed=1, target=3)
    assert len(practice) == 10 and (practice["stim_type"] == "target").sum() == 2
    assert (practice["block"] == 0).all()


def test_n170_design(erp_core_stimuli):
    trials = designs.n170_design(seed=1)
    assert len(trials) == 320
    ranges = {"face": (1, 40), "car": (41, 80),
              "scrambled_face": (101, 140), "scrambled_car": (141, 180)}
    for condition, (low, high) in ranges.items():
        codes = trials[trials["condition"] == condition]["event_code"]
        assert len(codes) == 80
        # every image twice, and all of them once before any repeats
        assert (codes.value_counts() == 2).all() and codes.between(low, high).all()
        assert codes.iloc[:40].nunique() == 40
    assert (trials[trials["category"] == "object"]["correct_button"] == 1).all()
    assert (trials[trials["category"] == "texture"]["correct_button"] == 2).all()
    assert _isis_within(trials, 1.1, 1.3)


def test_n170_event_codes_follow_the_image_numbers(erp_core_stimuli):
    table = designs.n170_stimuli()
    faces = table[table["condition"] == "face"]
    # numeric, not alphabetical, order: back_2 before back_10
    assert faces["file"].iloc[1].endswith("back_2.bmp") and faces["event_code"].iloc[1] == 2
    assert faces["file"].iloc[9].endswith("back_10.bmp") and faces["event_code"].iloc[9] == 10
    assert faces["practice"].sum() == 3 and (faces[faces["practice"]]["event_code"] == 0).all()
    cars = table[table["condition"] == "scrambled_car"]
    assert cars["event_code"].iloc[0] == 141 and cars["event_code"].iloc[39] == 180


def test_n170_practice(erp_core_stimuli):
    practice = designs.n170_practice(seed=1)
    assert len(practice) == 10
    assert (practice["category"] == "object").sum() == 6
    assert all("41" in f or "42" in f or "43" in f for f in practice["file"])


def test_mmn_design():
    trials = designs.mmn_design(seed=1)
    codes = trials["event_code"].to_numpy()
    assert len(trials) == 1000
    assert (trials["stim_type"] == "deviant").sum() == 200
    assert (codes[:15] == 180).all() and (codes == 180).sum() == 15
    assert (codes == 80).sum() == 785 and (codes == 70).sum() == 200
    deviants = np.flatnonzero(codes == 70)
    assert (codes[deviants - 1] != 70).all()
    assert _isis_within(trials, 0.45, 0.55)


def test_n2pc_design():
    trials = designs.n2pc_design(seed=1)
    assert len(trials) == 320
    assert sorted(trials.groupby("block")["target_color"].first()) == ["blue", "pink"]
    for _, block in trials.groupby("block"):
        assert block["target_color"].nunique() == 1
        assert (block["target_side"] == "left").sum() == 80
        assert (block["target_gap"] == "top").sum() == 80
    row = trials.iloc[0]
    expected = (100 * {"blue": 1, "pink": 2}[row["target_color"]]
                + 10 * {"left": 1, "right": 2}[row["target_side"]]
                + {"top": 1, "bottom": 2}[row["target_gap"]])
    assert row["event_code"] == expected
    assert set(trials["event_code"]) == {111, 112, 121, 122, 211, 212, 221, 222}
    assert ((trials["target_gap"] == "top") == (trials["correct_button"] == 1)).all()


def test_n2pc_layout():
    items = designs.n2pc_layout(2, "pink", "left", "bottom", "top")
    assert len(items) == 24
    left = [i for i in items if i["x"] < 0]
    right = [i for i in items if i["x"] > 0]
    assert len(left) == len(right) == 12
    pink = [i for i in items if i["color"] == "pink"]
    blue = [i for i in items if i["color"] == "blue"]
    assert len(pink) == len(blue) == 1
    assert pink[0]["x"] < 0 and pink[0]["gap"] == "bottom"
    assert blue[0]["x"] > 0 and blue[0]["gap"] == "top"
    black = [i for i in items if i["color"] == "black"]
    assert len(black) == 22 and {i["gap"] for i in black} <= {"left", "right"}
    # inside the search area, and no two squares overlapping
    assert all(0.2 <= abs(i["x"]) - 0.225 and abs(i["x"]) + 0.225 <= 2.7 for i in items)
    assert all(abs(i["y"]) + 0.225 <= 2.5 for i in items)
    for a in items:
        for b in items:
            if a is not b:
                assert abs(a["x"] - b["x"]) >= 0.45 or abs(a["y"] - b["y"]) >= 0.45


@pytest.mark.parametrize("gap, axis, sign", [("top", 1, 1), ("bottom", 1, -1),
                                             ("left", 0, -1), ("right", 0, 1)])
def test_n2pc_square_has_its_gap_on_the_named_side(gap, axis, sign):
    path = designs.n2pc_square_vertices(gap, size=0.45, gap_size=0.30, line_width=0.03)
    half = 0.195
    assert np.allclose(np.abs(path).max(), half)
    # the path starts and ends on the side with the gap, 0.30 apart
    assert np.allclose(path[[0, -1], axis], sign * half)
    assert np.isclose(np.abs(path[0] - path[-1]).max(), 0.30)


def test_n400_design(erp_core_stimuli):
    trials = designs.n400_design(seed=1)
    assert len(trials) == 120
    assert (trials["relatedness"] == "related").sum() == 60
    # each list is shown as a whole
    assert trials["word_list"].iloc[:60].nunique() == 1
    assert sorted(trials["word_list"].unique()) == [1, 2]
    for _, part in trials.groupby("word_list"):
        assert (part["relatedness"] == "related").sum() == 30
        assert part["prime"].nunique() == 60
    related = trials[trials["relatedness"] == "related"]
    assert set(related["event_code"]) == {211, 212} and set(related["prime_code"]) == {111, 112}
    unrelated = trials[trials["relatedness"] == "unrelated"]
    assert set(unrelated["event_code"]) == {221, 222}
    assert (related["correct_button"] == 1).all() and (unrelated["correct_button"] == 2).all()
    # words stay paired, are in upper case, and come from the first 30 rows
    assert all(p[:2] == t[:2] and p[2:] == t[2:] for p, t in
               zip(trials["prime"].str.replace("P", ""), trials["target"].str.replace("T", "")))
    assert trials["prime"].str.isupper().all()
    assert trials["prime"].str.extract(r"(\d+)")[0].astype(int).max() == 29
    assert _isis_within(trials, 0.9, 1.1, "prime_isi") and _isis_within(trials, 1.4, 1.6)


def test_n400_practice(erp_core_stimuli):
    practice = designs.n400_practice(seed=1)
    assert len(practice) == 10 and (practice["relatedness"] == "related").sum() == 5


def test_flankers_design():
    trials = designs.flankers_design(seed=1)
    assert len(trials) == 400
    for _, block in trials.groupby("block"):
        assert (block["event_code"].value_counts() == 10).all()
        assert set(block["event_code"]) == {11, 12, 21, 22}
    row = trials[(trials["target"] == "right") & (trials["flankers"] == "left")].iloc[0]
    assert row["event_code"] == 22 and row["correct_button"] == 2
    assert row["compatibility"] == "incompatible"
    assert designs.flankers_response_code(1, 22) == 122


def test_flankers_feedback():
    assert designs.flankers_feedback(0.05) == "speed_up"
    assert designs.flankers_feedback(0.15) == "ok"
    assert designs.flankers_feedback(0.25) == "slow_down"


def test_fetch_stimuli_unpacks_a_local_pack(tmp_path, monkeypatch):
    pack = tmp_path / "pack.pak"
    top = "ERP CORE (Version 11.20.18)/"
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr(top + "Face Perception N170/Stimuli/faces scrambled/S_back_1.bmp", b"x")
        archive.writestr(top + "Word Pair Judgment N400/Stimuli/N400_stimuli_list1_English.txt", b"a\tb\tc\td")
        archive.writestr(top + "Passive Auditory Oddball MMN/Stimuli/video.avi", b"v")
        archive.writestr(top + "Passive Auditory Oddball MMN/Scenarios/mmn.pcl", b"not a stimulus")
    monkeypatch.setattr(stimuli, "PACK_SHA256", stimuli._sha256(pack))
    folder = stimuli.fetch_stimuli(pack=pack, folder=tmp_path / "out")
    files = sorted(str(p.relative_to(folder)) for p in folder.rglob("*") if p.is_file())
    assert files == [".complete", "mmn/video.avi", "n170/scrambled_faces/S_back_1.bmp",
                     "n400/N400_stimuli_list1_English.txt"]
    assert pack.exists()


def test_fetch_stimuli_refuses_another_file(tmp_path):
    pack = tmp_path / "pack.pak"
    with zipfile.ZipFile(pack, "w") as archive:
        archive.writestr("something", b"else")
    with pytest.raises(RuntimeError, match="checksum"):
        stimuli.fetch_stimuli(pack=pack, folder=tmp_path / "out")
    assert not (tmp_path / "out" / ".complete").exists()


# Binning ---------------------------------------------------------------------

def _events(*pairs, sfreq=1000):
    return np.array([[int(round(t * sfreq)), 0, code] for t, code in pairs])


def test_every_design_code_is_in_the_reference(erp_core_stimuli):
    used = {
        "N170": designs.n170_design(1), "MMN": designs.mmn_design(1),
        "N2pc": designs.n2pc_design(1), "N400": designs.n400_design(1),
        "P3": designs.p3_design(1), "ERN": designs.flankers_design(1),
    }
    for component, trials in used.items():
        bins = ERP_CORE_REFERENCE[component]["bins"]
        if component == "ERN":
            binned = {c for rule in bins.values() for c in rule["before"][0]}
        else:
            binned = {c for rule in bins.values() for c in rule["codes"]}
        extra = {180} if component == "MMN" else set()
        assert set(trials["event_code"]) == binned | extra, component


def test_p3_bins_need_a_correct_response_in_time():
    events = _events((1.0, 11), (1.5, 201),      # rare, correct
                     (3.0, 12), (3.4, 202),      # frequent, wrong
                     (5.0, 13), (5.1, 201),      # frequent, too fast
                     (7.0, 21), (7.9, 201),      # frequent, correct
                     (9.0, 22))                  # rare, no response
    binned, event_id = analysis.assign_bins(events, 1000, "P3")
    assert event_id == {"rare": 1, "frequent": 2}
    assert binned.tolist() == [[1000, 0, 1], [7000, 0, 2]]


def test_mmn_standards_must_follow_a_standard():
    events = _events((0.0, 180), (0.6, 80), (1.2, 80), (1.8, 70), (2.4, 80), (3.0, 80))
    binned, event_id = analysis.assign_bins(events, 1000, "MMN")
    standards = binned[binned[:, 2] == event_id["standards"], 0].tolist()
    deviants = binned[binned[:, 2] == event_id["deviants"], 0].tolist()
    assert standards == [1200, 3000] and deviants == [1800]


def test_ern_and_lrp_are_locked_to_the_response():
    events = _events((1.0, 11), (1.4, 111),      # left target, left press: correct
                     (3.0, 22), (3.5, 122),      # right target, left press: error
                     (5.0, 12), (5.05, 212),     # too fast
                     (7.0, 21), (7.6, 121))      # left target, left press: correct
    ern, ern_id = analysis.assign_bins(events, 1000, "ERN")
    assert ern.tolist() == [[1400, 0, ern_id["correct"]], [3500, 0, ern_id["incorrect"]],
                            [7600, 0, ern_id["correct"]]]
    lrp, lrp_id = analysis.assign_bins(events, 1000, "LRP")
    assert lrp.tolist() == [[1400, 0, lrp_id["left_response"]], [7600, 0, lrp_id["left_response"]]]


def test_stimulus_delay_moves_stimuli_but_not_responses():
    events = _events((1.0, 111), (1.21, 201), (3.0, 11), (3.5, 111))
    n2pc, _ = analysis.assign_bins(events[:2], 1000, "N2pc", stimulus_delay=0.026)
    # 210 ms became 184 ms, which is outside the 200-1000 ms response window
    assert len(n2pc) == 0
    n2pc, _ = analysis.assign_bins(events[:2], 1000, "N2pc")
    assert n2pc[:, 0].tolist() == [1000]
    ern, _ = analysis.assign_bins(events[2:], 1000, "ERN", stimulus_delay=0.026)
    assert ern[:, 0].tolist() == [3500]


def test_make_epochs():
    mne = pytest.importorskip("mne")
    sfreq, seconds = 250, 40
    data = np.zeros((2, sfreq * seconds))
    for second, code in [(5, 11), (5.5, 201), (10, 12), (10.5, 201), (15, 13), (15.4, 202)]:
        data[1, int(second * sfreq)] = code
    info = mne.create_info(["Pz", "stim"], sfreq, ["eeg", "stim"])
    epochs = analysis.make_epochs(mne.io.RawArray(data, info, verbose=False), "P3", verbose=False)
    assert len(epochs["rare"]) == 1 and len(epochs["frequent"]) == 1
    assert np.isclose(epochs.tmin, -0.2) and np.isclose(epochs.tmax, 0.8)


def test_cedrus_marker_is_sent_as_a_bit_pattern():
    # Checks the call only. The Cedrus backend has not been tested on hardware.
    eeg_module = pytest.importorskip("eegnb.devices.eeg")

    class Xid:
        def activate_line(self, lines=None, bitmask=None):
            self.sent = (lines, bitmask)

    eeg = object.__new__(eeg_module.EEG)
    eeg.xid = Xid()
    eeg._xid_push_sample(222)
    assert eeg.xid.sent == (None, 222)
    with pytest.raises(ValueError):
        eeg._xid_push_sample(256)
