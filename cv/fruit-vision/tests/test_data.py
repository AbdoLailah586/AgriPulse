import shutil

import pytest
from make_synthetic_data import generate
from PIL import Image

from fruitvision.core.errors import DataError, ImageDecodeError
from fruitvision.data.dedup import merge_duplicates
from fruitvision.data.manifest import Record
from fruitvision.data.scan import scan
from fruitvision.data.split import group_split
from fruitvision.preprocessing.image import PreprocessSpec, load_image, to_array

CLASSES = ["unripe", "ripe"]


def test_scan_skips_corrupt_images(tmp_path):
    generate(tmp_path, "ripeness", CLASSES, groups=2, per_group=2)
    (tmp_path / "ripe" / "broken.jpg").write_bytes(b"not an image")
    records, invalid = scan(tmp_path, CLASSES)
    assert len(records) == 8 and len(invalid) == 1


def test_scan_rejects_wrong_labels(tmp_path):
    (tmp_path / "rotten").mkdir()
    with pytest.raises(DataError):
        scan(tmp_path, CLASSES)


def test_duplicates_share_a_group_and_conflicts_drop(tmp_path):
    generate(tmp_path, "ripeness", CLASSES, groups=1, per_group=1)
    original = next((tmp_path / "ripe").rglob("*.png"))
    copy = tmp_path / "copy.png"
    shutil.copy(original, copy)
    kept, pairs, _ = merge_duplicates([Record(str(original), 1, "a"), Record(str(copy), 1, "b")], 2)
    assert pairs == 1 and kept[0].group == kept[1].group
    kept, _, conflicts = merge_duplicates([Record(str(original), 1, "a"), Record(str(copy), 0, "b")], 2)
    assert kept == [] and len(conflicts) == 2


def test_group_split_has_no_leakage_and_is_reproducible():
    ratios = {"train": 0.7, "val": 0.15, "test": 0.15}
    def make():
        return [Record(f"{g}-{i}", g % 2, f"g{g}") for g in range(40) for i in range(3)]
    first, second = group_split(make(), ratios, 1), group_split(make(), ratios, 1)
    assert first == second
    for group in {r.group for r in first}:
        assert len({r.split for r in first if r.group == group}) == 1
    assert {(r.split, r.label) for r in first} == {(s, c) for s in ratios for c in (0, 1)}


def test_group_split_fails_with_too_few_groups():
    with pytest.raises(DataError):
        group_split([Record("a", 0, "x"), Record("b", 1, "y")], {"train": 0.7, "val": 0.15, "test": 0.15}, 0)


def test_preprocessing_shape_and_values():
    spec = PreprocessSpec(32, (0.5, 0.5, 0.5), (0.5, 0.5, 0.5))
    x = to_array(Image.new("RGB", (100, 50), (255, 255, 255)), spec)
    assert x.shape == (3, 32, 32) and x.dtype.name == "float32" and x.max() == pytest.approx(1.0)


def test_invalid_image(tmp_path):
    bad = tmp_path / "x.jpg"
    bad.write_bytes(b"123")
    with pytest.raises(ImageDecodeError):
        load_image(bad)
