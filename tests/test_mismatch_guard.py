import pytest

from app.services.mismatch_guard import GuardDecision, MismatchGuard
from app.schemas.image import ImageMetadataOutput


def metadata(
    subject: str,
    category: str = "animal",
    confidence: float = 0.94,
) -> ImageMetadataOutput:
    return ImageMetadataOutput(
        subject=subject,
        category=category,
        attributes=["wild", "forest"],
        caption=f"A {subject} in the forest",
        confidence=confidence,
    )


def test_compatible_fox_match_is_accepted() -> None:
    result = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata("red fox"),
        similarity_score=0.91,
    )

    assert result.decision is GuardDecision.ACCEPTED


def test_wolf_candidate_is_rejected_with_specific_explanation() -> None:
    result = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata("gray wolf"),
        similarity_score=0.96,
    )

    assert result.decision is GuardDecision.REJECTED
    assert result.reason == "Animal category mismatch: expected fox, detected wolf"


def test_synonym_in_post_is_matched_to_common_species_name() -> None:
    result = MismatchGuard().evaluate(
        "Ecology of Vulpes vulpes",
        metadata("red fox"),
        similarity_score=0.88,
    )

    assert result.decision is GuardDecision.ACCEPTED


def test_low_confidence_classification_is_rejected() -> None:
    result = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata("red fox", confidence=0.42),
        similarity_score=0.93,
    )

    assert result.decision is GuardDecision.REJECTED
    assert "confidence" in result.reason


def test_low_similarity_returns_no_confident_match() -> None:
    result = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata("red fox"),
        similarity_score=0.41,
    )

    assert result.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert "below threshold" in result.reason


def test_unknown_post_topic_returns_no_confident_match() -> None:
    result = MismatchGuard().evaluate(
        "A guide to celestial patterns",
        metadata("red fox"),
        similarity_score=0.95,
    )

    assert result.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert result.reason == "Post topic could not be confidently classified"


def test_category_mismatch_is_rejected() -> None:
    result = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata("car", category="vehicle"),
        similarity_score=0.91,
    )

    assert result.decision is GuardDecision.REJECTED
    assert result.reason == "Category mismatch: expected animal, detected vehicle"


@pytest.mark.parametrize("score", [float("nan"), -1.1, 1.1])
def test_invalid_similarity_score_is_rejected(score: float) -> None:
    with pytest.raises(ValueError, match="between -1 and 1"):
        MismatchGuard().evaluate(
            "The behavior of red foxes",
            metadata("red fox"),
            similarity_score=score,
        )
