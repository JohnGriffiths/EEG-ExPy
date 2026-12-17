"""A stand-in for the ERP CORE stimulus folder, so tests need no download."""

import pytest

from eegnb.experiments.erp_core import stimuli

FACE_NUMBERS = list(range(1, 44))


@pytest.fixture
def erp_core_stimuli(tmp_path, monkeypatch):
    folder = tmp_path / "erp_core"
    for name, prefix in [("faces", "back_"), ("cars", "back_V"),
                         ("scrambled_faces", "S_back_"), ("scrambled_cars", "S_back_V")]:
        (folder / "n170" / name).mkdir(parents=True)
        for number in FACE_NUMBERS:
            (folder / "n170" / name / f"{prefix}{number}.bmp").touch()
    (folder / "n400").mkdir()
    for name, rows in [("list1", 50), ("list2", 50), ("practice", 5)]:
        lines = [f"rp{i}\trt{i}\tup{i}\tut{i}" for i in range(rows)]
        (folder / "n400" / f"N400_stimuli_{name}_English.txt").write_text("\r\n".join(lines))
    (folder / "mmn").mkdir()
    for name in ("standard_stereo.wav", "deviant_stereo.wav", "video.avi"):
        (folder / "mmn" / name).touch()
    (folder / ".complete").touch()
    monkeypatch.setattr(stimuli, "STIMULI_DIR", folder)
    return folder
