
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


def test_itemised_layout_has_own_ground_truth_and_scores_grouped_repeated_rows(tmp_path):
    import json

    images = generate(tmp_path, layout="itemised")
    truth = json.loads((tmp_path / "ground-truth.json").read_text(encoding="utf-8"))
    assert truth["layout"] == "itemised"
    assert truth["printed_total"] == "2756.99"
    assert truth["printed_adjustments"] == {"tax": "10.00", "discount": "2.00", "rounding": "-0.01"}
    assert truth["rows"].count(["ITEM C", "2", "45.00", "90.00"]) == 2
    assert len(images) == 4
    assert len({p.read_bytes() for p in images}) == 4
    assert all(p.read_bytes().startswith(b"\x89PNG\r\n\x1a\n") for p in images)
    transcript = (
        "ITEM A 2 1,234.50 2,469.00\nITEM B 0.125 800.00 100.00\n"
        "ITEM C 2 45.00 90.00\nITEM C 2 45.00 90.00\n"
        "TOTAL TAX 10.00\nTOTAL DISCOUNT 2.00\nROUND OFF -0.01\nNET PAYABLE 2,756.99"
    )
    result = score(transcript, layout="itemised")
    assert result["exact_rows"] == result["expected_rows"] == result["candidate_rows"] == 4
    assert result["row_precision"] == result["row_recall"] == 1
    assert result["total_correct"]

    result = score(transcript.replace("2,469.00", "24,69.00"), layout="itemised")
    assert result["exact_rows"] == 3
    assert result["row_recall"] == 0.75
    assert not score(
        transcript.replace("NET PAYABLE 2,756.99", "NET PAYABLE 27,56.99"), layout="itemised"
    )["total_correct"]
