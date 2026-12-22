import pytest

from app.schemas.image import ImageMetadataOutput
from app.services.mismatch_guard import GuardDecision, MismatchGuard


def metadata(
    subject: str,
    category: str = "animal",
    confidence: float = 0.94,
    attributes: list[str] | None = None,
    caption: str | None = None,
) -> ImageMetadataOutput:
    return ImageMetadataOutput(
        subject=subject,
        category=category,
        attributes=attributes if attributes is not None else ["wild", "forest"],
        caption=caption if caption is not None else f"A {subject} in the forest",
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


def test_puppies_subject_is_normalized_to_dog() -> None:
    result = MismatchGuard().evaluate(
        "Canine play and social signals\nDogs use play behavior during social interaction.",
        metadata(
            "puppies",
            category="animals",
            attributes=["white fur", "grass background", "playful interaction"],
            caption="Two fluffy white puppies are playfully wrestling on a green lawn.",
        ),
        similarity_score=0.82,
    )

    assert result.decision is GuardDecision.ACCEPTED


def test_dog_breed_subject_is_normalized_to_dog() -> None:
    result = MismatchGuard().evaluate(
        "Domestic dogs interpret human gestures",
        metadata(
            "Golden Retriever",
            category="Animal",
            attributes=["orange fur", "close-up shot"],
            caption="A golden retriever is captured in a close-up portrait.",
        ),
        similarity_score=0.84,
    )

    assert result.decision is GuardDecision.ACCEPTED


def test_pups_resolves_to_wolf_only_when_context_supports_wolf() -> None:
    wolf_post = "How wolves raise their pups\nWolf pack members protect and feed growing pups."

    supported = MismatchGuard().evaluate(
        wolf_post,
        metadata(
            "pups",
            category="Wildlife",
            attributes=["Adult gray wolf", "Burrow setting"],
            caption="Gray wolf pups rest outside a burrow.",
        ),
        similarity_score=0.85,
    )
    ambiguous = MismatchGuard().evaluate(
        wolf_post,
        metadata(
            "pups",
            category="Wildlife",
            attributes=["Burrow setting", "Natural lighting"],
            caption="Three young pups rest outside a burrow.",
        ),
        similarity_score=0.85,
    )
    wrong_post = MismatchGuard().evaluate(
        "Domestic dogs raise healthy litters",
        metadata(
            "pups",
            category="Wildlife",
            attributes=["Adult gray wolf", "Burrow setting"],
            caption="Gray wolf pups rest outside a burrow.",
        ),
        similarity_score=0.85,
    )

    assert supported.decision is GuardDecision.ACCEPTED
    assert ambiguous.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert wrong_post.decision is GuardDecision.REJECTED


def test_cubs_resolves_to_bear_only_when_context_supports_bear() -> None:
    bear_post = "How brown bears raise young\nBears forage and care for cubs."

    supported = MismatchGuard().evaluate(
        bear_post,
        metadata(
            "cubs",
            category="Wildlife",
            attributes=["Mother brown bear", "Forest setting"],
            caption="Two bear cubs walk beside an adult brown bear.",
        ),
        similarity_score=0.83,
    )
    ambiguous = MismatchGuard().evaluate(
        bear_post,
        metadata(
            "cubs",
            category="Wildlife",
            attributes=["Forest setting"],
            caption="Two small cubs in a forest setting.",
        ),
        similarity_score=0.83,
    )
    fox_cubs = MismatchGuard().evaluate(
        bear_post,
        metadata(
            "Fox family",
            category="Wildlife",
            attributes=["Several fox cubs"],
            caption="A family of foxes is gathered together.",
        ),
        similarity_score=0.83,
    )

    assert supported.decision is GuardDecision.ACCEPTED
    assert ambiguous.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert fox_cubs.decision is GuardDecision.REJECTED


def test_kits_resolves_to_fox_only_when_context_supports_fox() -> None:
    fox_post = "Red foxes raise young in spring"

    supported = MismatchGuard().evaluate(
        fox_post,
        metadata(
            "kits",
            category="Wildlife",
            attributes=["Red fox adult", "Grassy den"],
            caption="Young fox kits near their den.",
        ),
        similarity_score=0.82,
    )
    ambiguous = MismatchGuard().evaluate(
        fox_post,
        metadata(
            "kits",
            category="Wildlife",
            attributes=["Grassy den"],
            caption="Young kits near a den.",
        ),
        similarity_score=0.82,
    )

    assert supported.decision is GuardDecision.ACCEPTED
    assert ambiguous.decision is GuardDecision.NO_CONFIDENT_MATCH


def test_canine_is_treated_as_animal_evidence_not_dog() -> None:
    dog_post = "Domestic dogs interpret human gestures"
    canine_image = metadata(
        "canine",
        category="Wildlife",
        attributes=["Four legs", "Outdoor setting"],
        caption="A wild canine standing in tall grass.",
    )

    dog_result = MismatchGuard().evaluate(dog_post, canine_image, similarity_score=0.88)
    general_animal_result = MismatchGuard().evaluate(
        "Canine vocalizations in the wild",
        canine_image,
        similarity_score=0.88,
    )

    assert dog_result.decision is GuardDecision.NO_CONFIDENT_MATCH
    assert general_animal_result.decision is GuardDecision.ACCEPTED


@pytest.mark.parametrize("scene_category", ["Outdoor Activity", "Nature", "Portrait"])
def test_ambiguous_scene_category_without_animal_evidence_is_not_accepted(
    scene_category: str,
) -> None:
    result = MismatchGuard().evaluate(
        "Wild animals in mountain habitats",
        metadata(
            "Hiker",
            category=scene_category,
            attributes=["Backpack", "Mountain trail"],
            caption="A person hiking along a mountain trail.",
        ),
        similarity_score=0.86,
    )

    assert result.decision is GuardDecision.NO_CONFIDENT_MATCH


def test_outdoor_activity_with_dog_evidence_is_accepted() -> None:
    result = MismatchGuard().evaluate(
        "Domestic dogs enjoy playing fetch",
        metadata(
            "Man and Dog",
            category="Outdoor Activity",
            attributes=["Man throwing a ball", "Dog catching a ball"],
            caption="A man and his dog are playing fetch in a park.",
        ),
        similarity_score=0.82,
    )

    assert result.decision is GuardDecision.ACCEPTED


@pytest.mark.parametrize("raw_category", ["Wildlife", "animals", "Animal"])
def test_category_variants_normalize_to_animal(raw_category: str) -> None:
    result = MismatchGuard().evaluate(
        "Domestic dogs in parks",
        metadata("two dogs", category=raw_category),
        similarity_score=0.85,
    )

    assert result.decision is GuardDecision.ACCEPTED


def test_dog_post_rejects_wolf_image_and_accepts_dog_image() -> None:
    dog_post = "Canine play and social signals\nDogs use play behavior during social interaction."

    wolf_result = MismatchGuard().evaluate(
        dog_post,
        metadata(
            "Wolf",
            category="Wildlife",
            attributes=["Gray fur", "Canine"],
            caption="A gray wolf standing in a forest.",
        ),
        similarity_score=0.90,
    )
    dog_result = MismatchGuard().evaluate(
        dog_post,
        metadata(
            "two dogs",
            category="animals",
            attributes=["running", "playing with a ball"],
            caption="Two dogs are running and playing with a ball outdoors.",
        ),
        similarity_score=0.82,
    )

    assert wolf_result.decision is GuardDecision.REJECTED
    assert dog_result.decision is GuardDecision.ACCEPTED


def test_conflicting_subject_and_caption_is_never_accepted() -> None:
    fox_vs_wolf = MismatchGuard().evaluate(
        "The behavior of red foxes",
        metadata(
            "red fox",
            category="wildlife",
            attributes=["orange fur", "snow"],
            caption="A gray wolf standing in the snow.",
        ),
        similarity_score=0.92,
    )
    wolf_vs_dog = MismatchGuard().evaluate(
        "How wolves hunt in packs",
        metadata(
            "Wolf",
            category="Wildlife",
            attributes=["Domestic dog collar", "Snow"],
            caption="A gray wolf standing in a snowy field.",
        ),
        similarity_score=0.92,
    )
    incompatible_young = MismatchGuard().evaluate(
        "Bear foraging before winter",
        metadata(
            "kits",
            category="Wildlife",
            attributes=["Brown fur"],
            caption="A brown bear in the forest.",
        ),
        similarity_score=0.92,
    )

    assert fox_vs_wolf.decision in {GuardDecision.REJECTED, GuardDecision.NO_CONFIDENT_MATCH}
    assert wolf_vs_dog.decision in {GuardDecision.REJECTED, GuardDecision.NO_CONFIDENT_MATCH}
    assert incompatible_young.decision in {GuardDecision.REJECTED, GuardDecision.NO_CONFIDENT_MATCH}
