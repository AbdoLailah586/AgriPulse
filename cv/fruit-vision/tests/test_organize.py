from organize_ripeness import find_dataset, plan


def test_keeps_originals_only_and_one_copy(tmp_path):
    outer = tmp_path / "x" / "dataset"
    for base in (outer, outer / "dataset"):
        for split in ("train", "test"):
            for folder, names in {
                "freshapples": ["Screen Shot 2018-06-08 at 5.13.25 PM.png",
                                "rotated_by_15_Screen Shot 2018-06-08 at 5.13.25 PM.png"],
                "rottenapples": ["Screen Shot 2018-06-07 at 2.45.09 PM.png"],
                "unripe apple": ["12.jpg", "aug_0_5.jpg"],
            }.items():
                (base / split / folder).mkdir(parents=True)
                for name in names:
                    (base / split / folder / name).write_bytes(b"x")
    assert find_dataset(tmp_path) == outer
    items = plan(outer)
    assert len(items) == 4
    assert {label for _, label, _, _ in items} == {"ripe", "unripe"}
    assert not any("aug" in n or "rotated" in n for *_, n in items)
