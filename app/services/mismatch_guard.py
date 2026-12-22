import math
import re
from dataclasses import dataclass
from enum import Enum

from app.core.config import get_settings
from app.schemas.image import ImageMetadataOutput


class GuardDecision(str, Enum):
    ACCEPTED = "accepted"
    REJECTED = "rejected"
    NO_CONFIDENT_MATCH = "no_confident_match"


@dataclass(frozen=True)
class GuardResult:
    decision: GuardDecision
    reason: str


@dataclass(frozen=True)
class NormalizedImageMetadata:
    category: str | None
    subject_species: frozenset[str]
    all_species: frozenset[str]
    has_species_conflict: bool
    has_category_conflict: bool


_SPECIES_ALIASES: dict[str, tuple[str, ...]] = {
    "fox": (
        "red fox",
        "red foxes",
        "arctic fox",
        "arctic foxes",
        "silver fox",
        "silver foxes",
        "vulpes vulpes",
        "foxes",
        "fox",
        "vixens",
        "vixen",
        "fox pup",
        "fox pups",
        "fox cub",
        "fox cubs",
        "fox kit",
        "fox kits",
    ),
    "wolf": (
        "gray wolf",
        "gray wolves",
        "grey wolf",
        "grey wolves",
        "timber wolf",
        "timber wolves",
        "mexican wolf",
        "mexican wolves",
        "arctic wolf",
        "arctic wolves",
        "canis lupus",
        "wolves",
        "wolf",
        "lobo",
        "wolf pup",
        "wolf pups",
        "wolf cub",
        "wolf cubs",
    ),
    "dog": (
        "domestic dog",
        "domestic dogs",
        "canis lupus familiaris",
        "canis familiaris",
        "golden retriever",
        "golden retrievers",
        "labrador retriever",
        "labrador retrievers",
        "labrador",
        "cocker spaniel",
        "cocker spaniels",
        "cane corso",
        "sharr mountain dog",
        "mountain dog",
        "german shepherd",
        "german shepherds",
        "border collie",
        "border collies",
        "siberian husky",
        "mixed breed dog",
        "mixed breed dogs",
        "rescue dog",
        "rescue dogs",
        "sled dog",
        "sled dogs",
        "poodle",
        "poodles",
        "beagle",
        "beagles",
        "bulldog",
        "bulldogs",
        "terrier",
        "terriers",
        "hound",
        "hounds",
        "puppies",
        "puppy",
        "dogs",
        "dog",
        "dog pup",
        "dog pups",
    ),
    "bear": (
        "kodiak brown bear",
        "kodiak bear",
        "kodiak bears",
        "brown bear",
        "brown bears",
        "grizzly bear",
        "grizzly bears",
        "grizzly",
        "grizzlies",
        "black bear",
        "black bears",
        "polar bear",
        "polar bears",
        "ursus arctos",
        "ursus maritimus",
        "ursus americanus",
        "bears",
        "bear",
        "bear cub",
        "bear cubs",
    ),
}
_CATEGORY_ALIASES: dict[str, tuple[str, ...]] = {
    "animal": (
        "animals",
        "animal",
        "wildlife",
        "fauna",
        "mammal",
        "mammals",
        "pet",
        "pets",
        "canines",
        "canine",
    ),
    "plant": ("plants", "plant", "flora", "tree", "trees", "botanical"),
    "vehicle": (
        "vehicles",
        "vehicle",
        "car",
        "cars",
        "truck",
        "trucks",
        "automobile",
        "automobiles",
    ),
}
_YOUNG_ANIMAL_SPECIES: dict[str, frozenset[str]] = {
    "pup": frozenset({"wolf", "dog", "fox"}),
    "pups": frozenset({"wolf", "dog", "fox"}),
    "cub": frozenset({"bear", "fox", "wolf"}),
    "cubs": frozenset({"bear", "fox", "wolf"}),
    "kit": frozenset({"fox"}),
    "kits": frozenset({"fox"}),
}


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _contains_term(text: str, term: str) -> bool:
    return f" {_normalize(term)} " in f" {text} "


def _find_species(text: str) -> set[str]:
    normalized = _normalize(text)
    if not normalized:
        return set()
    return {
        species
        for species, aliases in _SPECIES_ALIASES.items()
        if any(_contains_term(normalized, alias) for alias in aliases)
    }


def _find_category(text: str) -> str | None:
    normalized = _normalize(text)
    if not normalized:
        return None
    for category, aliases in _CATEGORY_ALIASES.items():
        if any(_contains_term(normalized, alias) for alias in aliases):
            return category
    return None


def _young_terms(text: str) -> set[str]:
    normalized = _normalize(text)
    if not normalized:
        return set()
    return {term for term in _YOUNG_ANIMAL_SPECIES if _contains_term(normalized, term)}


def normalize_image_metadata(image_metadata: ImageMetadataOutput) -> NormalizedImageMetadata:
    """Normalize raw vision metadata into canonical category and species signals."""
    subject_species = _find_species(image_metadata.subject)
    attributes_text = " ".join(image_metadata.attributes)
    attribute_species = _find_species(attributes_text)
    caption_species = _find_species(image_metadata.caption)
    all_species = subject_species | attribute_species | caption_species

    has_species_conflict = len(all_species) > 1
    if not subject_species:
        subject_young = _young_terms(image_metadata.subject)
        if subject_young and all_species:
            for term in subject_young:
                if not all_species.issubset(_YOUNG_ANIMAL_SPECIES[term]):
                    has_species_conflict = True

    explicit_category = _find_category(image_metadata.category)
    subject_category = _find_category(image_metadata.subject)
    has_category_conflict = (
        explicit_category is not None
        and subject_category is not None
        and explicit_category != subject_category
    )

    category = explicit_category or subject_category
    if category is None and (
        all_species
        or _find_category(attributes_text) == "animal"
        or _find_category(image_metadata.caption) == "animal"
    ):
        category = "animal"

    return NormalizedImageMetadata(
        category=category,
        subject_species=frozenset(subject_species),
        all_species=frozenset(all_species),
        has_species_conflict=has_species_conflict,
        has_category_conflict=has_category_conflict,
    )


class MismatchGuard:
    def __init__(
        self,
        similarity_threshold: float | None = None,
        confidence_threshold: float | None = None,
    ) -> None:
        settings = get_settings()
        self.similarity_threshold = (
            similarity_threshold
            if similarity_threshold is not None
            else settings.similarity_threshold
        )
        self.confidence_threshold = (
            confidence_threshold
            if confidence_threshold is not None
            else settings.confidence_threshold
        )

    def evaluate(
        self,
        post_text: str,
        image_metadata: ImageMetadataOutput,
        similarity_score: float,
    ) -> GuardResult:
        if not math.isfinite(similarity_score) or not -1.0 <= similarity_score <= 1.0:
            raise ValueError("Similarity score must be finite and between -1 and 1")

        expected_species = _find_species(post_text)
        expected_category = _find_category(post_text)
        if expected_species:
            expected_category = "animal"
        if expected_category is None:
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                "Post topic could not be confidently classified",
            )

        normalized = normalize_image_metadata(image_metadata)
        if normalized.has_category_conflict:
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                "Conflicting category evidence in image metadata",
            )

        detected_category = normalized.category
        if detected_category is not None and detected_category != expected_category:
            return GuardResult(
                GuardDecision.REJECTED,
                f"Category mismatch: expected {expected_category}, detected {detected_category}",
            )
        if detected_category is None:
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                "Image category could not be verified against the expected topic",
            )

        if expected_species:
            expected_label = "/".join(sorted(expected_species))
            if (
                normalized.subject_species
                and not expected_species.intersection(normalized.subject_species)
            ):
                detected_label = "/".join(sorted(normalized.subject_species))
                return GuardResult(
                    GuardDecision.REJECTED,
                    f"Animal category mismatch: expected {expected_label}, detected {detected_label}",
                )
            if (
                normalized.all_species
                and not expected_species.intersection(normalized.all_species)
            ):
                detected_label = "/".join(sorted(normalized.all_species))
                return GuardResult(
                    GuardDecision.REJECTED,
                    f"Animal category mismatch: expected {expected_label}, detected {detected_label}",
                )

        if image_metadata.confidence < self.confidence_threshold:
            return GuardResult(
                GuardDecision.REJECTED,
                "Image classification confidence "
                f"{image_metadata.confidence:.2f} is below threshold "
                f"{self.confidence_threshold:.2f}",
            )

        if normalized.has_species_conflict:
            detected_label = "/".join(sorted(normalized.all_species))
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                "Conflicting species evidence in image metadata"
                + (f": {detected_label}" if detected_label else ""),
            )

        if expected_species and not normalized.all_species:
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                "Candidate subject could not be verified against the expected animal",
            )

        if similarity_score < self.similarity_threshold:
            return GuardResult(
                GuardDecision.NO_CONFIDENT_MATCH,
                f"Similarity score {similarity_score:.2f} is below threshold "
                f"{self.similarity_threshold:.2f}",
            )

        return GuardResult(
            GuardDecision.ACCEPTED,
            "Strong semantic match and compatible subject/category",
        )
