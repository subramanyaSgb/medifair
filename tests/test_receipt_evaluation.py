
from evaluation.synthetic_receipt import generate, score


def test_variants_are_repeatable_pngs_and_distinct(tmp_path):
    first = generate(tmp_path / "a")
    second = generate(tmp_path / "b")
    assert {p.stem for p in first} == {"plain", "faded", "skewed", "blurred"}
    contents = [p.read_bytes() for p in first]
    assert contents == [p.read_bytes() for p in second]
    assert len(set(contents)) == 4
    assert all(data.startswith(b"\x89PNG\r\n\x1a\n") for data in contents)
    assert all(len(data) < 500_000 for data in contents)


def test_scoring_retains_truth_and_counts_misses_and_extras():
    report = score("ITEM A 2 10.00 20.00\nITEM B 3 7.50 22.50\nTOTAL 42.50")
    assert report["exact_rows"] == 2
    assert report["expected_rows"] == 2
    assert report["row_precision"] == 1
    assert report["row_recall"] == 1
    assert report["total_correct"]

    report = score("ITEM A 2 10.00 20.00\nITEM B 3 7.50 22.80\nITEM C 1 3.00 3.00")
    assert report["exact_rows"] == 1
    assert report["row_precision"] == 1 / 3
    assert report["row_recall"] == 1 / 2
    assert not report["total_correct"]
    assert score("")["row_precision"] is None


def test_duplicate_rows_and_totals_are_not_silently_collapsed():
    report = score("ITEM A 2 10.00 20.00\nITEM A 2 10.00 20.00\nTOTAL 42.50\nTOTAL 42.50")
    assert report["exact_rows"] == 1
    assert report["candidate_rows"] == 2
    assert not report["total_correct"]
