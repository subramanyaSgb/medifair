"""Offline, exact-only identity groundwork. No pricing or clinical inference."""

import re
from collections.abc import Iterable
from dataclasses import dataclass
from decimal import Decimal

_MAX_DESCRIPTION = 1000
_TEXT = re.compile(r"[^.;|/+=?\n\r\t]{1,100}\Z")
_AMOUNT = re.compile(r"([0-9]{1,6}(?:\.[0-9]{1,6})?)\s*(mcg|mg|g|iu|units?)", re.IGNORECASE)
_COMPOUND = re.compile(r"[,;&]|\b(?:and|or)\b", re.IGNORECASE)
_COUNT = re.compile(r"[1-9][0-9]{0,5}")
_PACK = re.compile(r"([1-9][0-9]{0,5}) (tablets?|capsules?|vials?|ampoules?|sachets?)")
_FORMS = {"tablet", "capsule", "vial", "ampoule", "sachet"}
_ROUTES = {"oral", "sublingual", "buccal", "intravenous", "intramuscular", "subcutaneous"}
_RELEASES = {"immediate", "sustained", "extended", "delayed", "controlled", "modified"}
_UNKNOWN = {"unknown", "not printed", "not known", "none", "n/a", "na", "unspecified", "not applicable"}


def _canonical(value: str) -> str:
    # Do not remove punctuation, reorder words, transliterate, or drop brand suffixes.
    return " ".join(value.lower().split())


def _known_text(value: str) -> bool:
    return (
        bool(_TEXT.fullmatch(value))
        and _canonical(value) not in _UNKNOWN
        and any(char.isalpha() for char in value)
    )


@dataclass(frozen=True)
class Strength:
    amount: Decimal
    unit: str


@dataclass(frozen=True)
class Ingredient:
    name: str
    salt: str
    strength: Strength

    def key(self) -> tuple[str, str, Decimal, str]:
        return _canonical(self.name), _canonical(self.salt), self.strength.amount, self.strength.unit


@dataclass(frozen=True)
class Pack:
    count: int
    unit: str


@dataclass(frozen=True)
class MedicineIdentity:
    brand: str
    ingredients: tuple[Ingredient, ...] = ()
    form: str | None = None
    route: str | None = None
    release: str | None = None
    pack: Pack | None = None
    issues: tuple[str, ...] = ()

    @property
    def is_complete(self) -> bool:
        return (
            not self.issues and _known_text(self.brand) and bool(self.ingredients)
            and len({_canonical(item.name) for item in self.ingredients}) == len(self.ingredients)
            and all(
                _explicit_component(item.name) and _explicit_component(item.salt)
                and item.strength.amount.is_finite() and item.strength.amount > 0
                and item.strength.unit in {"mcg", "mg", "g", "iu", "unit"}
                for item in self.ingredients
            )
            and self.form in _FORMS and self.route in _ROUTES and self.release in _RELEASES
            and self.pack is not None and self.pack.count > 0 and self.pack.unit == self.form
        )

    def exact_key(self):
        if not self.is_complete:
            return None
        return (
            _canonical(self.brand), tuple(sorted(ingredient.key() for ingredient in self.ingredients)),
            self.form, self.route, self.release, self.pack,
        )


def _explicit_component(value: str) -> bool:
    return _known_text(value) and not _COMPOUND.search(value)


def _ingredient(value: str) -> Ingredient | None:
    fields = [part.strip() for part in value.split("|")]
    if len(fields) != 3 or not all(_explicit_component(part) for part in fields[:2]):
        return None
    measure = _AMOUNT.fullmatch(fields[2])
    if measure is None:
        return None
    amount = Decimal(measure[1])
    if amount <= 0:
        return None
    unit = measure[2].lower()
    unit = "unit" if unit == "units" else unit
    return Ingredient(fields[0], fields[1], Strength(amount, unit))


def parse_identity(description: str) -> MedicineIdentity:
    """Read only explicitly labelled fields using the grammar in MEDICINE_IDENTITY.md."""
    if (
        not isinstance(description, str) or len(description) > _MAX_DESCRIPTION
        or not description.isprintable()
    ):
        return MedicineIdentity("", issues=("invalid_description",))
    brand, *segments = (part.strip() for part in description.split(";"))
    ingredients = []
    issues = set()
    fields = {}
    if not _known_text(brand):
        issues.add("invalid_brand")
    for segment in segments:
        key, equals, value = segment.partition("=")
        key, value = _canonical(key), value.strip()
        if not equals or key not in {"ingredient", "form", "route", "release", "pack"}:
            issues.add("unknown_field")
        elif key == "ingredient":
            ingredient = _ingredient(value)
            if ingredient is None:
                issues.add("invalid_ingredient")
            elif any(_canonical(ingredient.name) == _canonical(item.name) for item in ingredients):
                issues.add("duplicate_ingredient")
            else:
                ingredients.append(ingredient)
        elif key in fields:
            issues.add(f"duplicate_{key}")
        else:
            fields[key] = _canonical(value)
    if not ingredients:
        issues.add("missing_ingredients")
    form, route, release = (fields.get(key) for key in ("form", "route", "release"))
    for key, allowed in (("form", _FORMS), ("route", _ROUTES), ("release", _RELEASES)):
        if fields.get(key) not in allowed:
            issues.add(f"missing_or_unsupported_{key}")
    pack_match = _PACK.fullmatch(fields.get("pack", ""))
    pack = Pack(int(pack_match[1]), pack_match[2].removesuffix("s")) if pack_match else None
    if pack is None:
        issues.add("missing_or_unsupported_pack")
    elif pack.unit != form:
        issues.add("conflicting_pack_and_form")
    return MedicineIdentity(brand, tuple(ingredients), form, route, release, pack, tuple(sorted(issues)))


def select_exact(billed: MedicineIdentity, candidates: Iterable[MedicineIdentity]) -> MedicineIdentity | None:
    """Return one complete exact identity, or abstain; duplicate matches are ambiguous."""
    key = billed.exact_key()
    if key is None:
        return None
    match = None
    for candidate in candidates:
        if candidate.exact_key() == key:
            if match is not None:
                return None
            match = candidate
    return match


def resolve_billed_units(billed: MedicineIdentity, quantity: str, basis: str) -> int | None:
    """Return discrete count only for an explicit 'pack' or 'unit' basis; do not size partial strips."""
    if not billed.is_complete or not isinstance(quantity, str) or not _COUNT.fullmatch(quantity):
        return None
    count = int(quantity)
    if basis == "unit":
        return count
    if basis == "pack" and billed.pack is not None:
        return count * billed.pack.count
    return None
