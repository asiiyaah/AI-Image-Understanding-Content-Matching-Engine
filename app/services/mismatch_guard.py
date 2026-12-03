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


_SPECIES_ALIASES = {
    "fox": ("red fox", "foxes", "fox", "vulpes vulpes"),
    "wolf": ("gray wolf", "grey wolf", "wolves", "wolf", "canis lupus"),
    "dog": ("canis familiaris", "dogs", "dog"),
    "bear": ("ursus arctos", "bears", "bear"),
}
_CATEGORY_ALIASES = {
    "animal": ("animals", "animal", "wildlife"),
    "plant": ("plants", "plant", "flora"),
    "vehicle": ("vehicles", "vehicle", "car", "truck"),
}


def _normalize(value: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", value.lower()).strip()


def _contains_term(text: str, term: str) -> bool:
    return f" {_normalize(term)} " in f" {text} "


def _find_species(text: str) -> set[str]:
    normalized = _normalize(text)
    return {
        species
        for species, aliases in _SPECIES_ALIASES.items()
        if any(_contains_term(normalized, alias) for alias in aliases)
    }


def _find_category(text: str) -> str | None:
    normalized = _normalize(text)
    for category, aliases in _CATEGORY_ALIASES.items():
        if any(_contains_term(normalized, alias) for alias in aliases):
            return category
    return None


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

        detected_category = _find_category(image_metadata.category)
        if detected_category is None:
            detected_category = _find_category(image_metadata.subject)
        if detected_category is not None and detected_category != expected_category:
            return GuardResult(
                GuardDecision.REJECTED,
                f"Category mismatch: expected {expected_category}, detected {detected_category}",
            )

        detected_species = _find_species(image_metadata.subject)
        if expected_species and detected_species and not expected_species.intersection(detected_species):
            expected_label = "/".join(sorted(expected_species))
            detected_label = "/".join(sorted(detected_species))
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

        if expected_species and not detected_species:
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
