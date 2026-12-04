from dataclasses import replace

import pytest

from app.medicine_identity import parse_identity, resolve_billed_units, select_exact

COMPLETE = (
    "Demo Pill-X SR; ingredient=Fictional 1|Free base|12.50 mg; "
    "form=tablet; route=oral; release=sustained; pack=10 tablets"
)


def test_complete_explicit_identity_preserves_suffix_and_explicit_salt():
    identity = parse_identity(COMPLETE)
    assert identity.is_complete
    assert identity.brand == "Demo Pill-X SR"
    assert identity.ingredients[0].salt == "Free base"
    assert str(identity.ingredients[0].strength.amount) == "12.50"
    assert identity.pack.count == 10


@pytest.mark.parametrize(
    "description",
    [
        "Demo Pill-X SR 12.5 mg 10 tablets",
        COMPLETE.replace("|Free base|", "||"),
        COMPLETE.replace("12.50 mg", "12.50 mg/5 mL"),
        COMPLETE.replace("12.50 mg", "12.50 mg; pack=7 tablets"),
        COMPLETE.replace("sustained", "XR/SR"),
        COMPLETE.replace("10 tablets", "2 x 5 tablets"),
        COMPLETE.replace("10 tablets", "10 capsules"),
        COMPLETE.replace("12.50", "0"),
        COMPLETE.replace("12.50", "1e4"),
        COMPLETE.replace("route=oral;", ""),
        COMPLETE.replace("Fictional 1", "Fictional 1 / Fictional 2"),
        COMPLETE + "; notes=guess",
    ],
)
def test_abstains_on_missing_ambiguous_or_unsupported_fields(description):
    assert not parse_identity(description).is_complete
    assert select_exact(parse_identity(description), [parse_identity(COMPLETE)]) is None


def test_exact_candidate_match_and_no_tie_break_or_fuzzy_match():
    bill = parse_identity(COMPLETE)
    equivalent = parse_identity(COMPLETE.lower().replace("12.50", "12.5"))
    assert select_exact(bill, [equivalent]) is equivalent
    assert select_exact(bill, [equivalent, equivalent]) is None
    mismatches = [
        COMPLETE.replace("Pill-X", "Pill X"),
        COMPLETE.replace("Pill-X SR", "Pill-X XR"),
        COMPLETE.replace("sustained", "extended"),
        COMPLETE.replace("Free base", "Hydrochloride"),
        COMPLETE.replace("12.50 mg", "0.01250 g"),
        COMPLETE.replace("route=oral", "route=sublingual"),
        COMPLETE.replace("10 tablets", "12 tablets"),
    ]
    assert all(select_exact(bill, [parse_identity(value)]) is None for value in mismatches)
    assert select_exact(replace(bill, brand=""), [equivalent]) is None


def test_match_every_component_independent_of_explicit_printed_order():
    extra = "ingredient=Fictional 2|Sodium|2.5 mg; "
    a = parse_identity(COMPLETE.replace("form=", extra + "form="))
    b = parse_identity(COMPLETE.replace("ingredient=", extra + "ingredient=", 1))
    reduced = parse_identity(COMPLETE)
    assert select_exact(a, [b]) is b
    assert select_exact(a, [reduced]) is None
    duplicate = parse_identity(COMPLETE.replace("form=", "ingredient=Fictional 1|Sodium|1 mg; form="))
    assert not duplicate.is_complete


def test_billed_basis_needs_independent_explicit_quantity_and_pack():
    bill = parse_identity(COMPLETE)
    assert resolve_billed_units(bill, "2", "pack") == 20
    assert resolve_billed_units(bill, "2", "unit") == 2
    assert resolve_billed_units(bill, "2", "") is None
    assert resolve_billed_units(bill, "2", "strip") is None
    assert resolve_billed_units(bill, "1.5", "pack") is None
    assert resolve_billed_units(bill, "2.0", "pack") is None
    assert resolve_billed_units(bill, "0", "pack") is None
    assert resolve_billed_units(parse_identity("Demo Pill-X;"), "2", "pack") is None
