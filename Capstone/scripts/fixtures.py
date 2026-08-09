from dataclasses import dataclass
from uuid import UUID

TENANT_ID = UUID("00000000-0000-4000-8000-000000000001")
FOX_IMAGE_ID = UUID("10000000-0000-4000-8000-000000000001")
WOLF_IMAGE_ID = UUID("10000000-0000-4000-8000-000000000002")
FOX_POST_ID = UUID("20000000-0000-4000-8000-000000000001")
FORCED_FOX_POST_ID = UUID("20000000-0000-4000-8000-000000000002")
ZERO_MATCH_POST_ID = UUID("20000000-0000-4000-8000-000000000003")
DIMENSION = 768


def basis_vector(index: int) -> list[float]:
    vector = [0.0] * DIMENSION
    vector[index] = 1.0
    return vector


@dataclass(frozen=True)
class ImageFixture:
    id: UUID
    external_id: str
    url: str
    subject: str
    category: str
    attributes: list[str]
    caption: str
    confidence: float
    vector: list[float]


_PHOTO_IDS = (
    "photo-1474511320723-9a56873867b5",
    "photo-1564466809058-bf4114d55352",
    "photo-1518877593221-1f28583780b4",
    "photo-1500530855697-b586d89ba3ee",
    "photo-1441974231531-c6227db76b6e",
)


def image_fixtures() -> list[ImageFixture]:
    fixtures = [
        ImageFixture(
            FOX_IMAGE_ID,
            "seed-fox",
            f"https://images.unsplash.com/{_PHOTO_IDS[0]}?auto=format&fit=crop&w=1200&q=80",
            "red fox",
            "fox",
            ["red fox", "Vulpes vulpes", "wildlife"],
            "A red fox (Vulpes vulpes) standing in a woodland clearing.",
            0.99,
            basis_vector(0),
        ),
        ImageFixture(
            WOLF_IMAGE_ID,
            "seed-wolf",
            f"https://images.unsplash.com/{_PHOTO_IDS[1]}?auto=format&fit=crop&w=1200&q=80",
            "gray wolf",
            "wolf",
            ["gray wolf", "Canis lupus", "wildlife"],
            "A gray wolf (Canis lupus) watching from a snowy forest.",
            0.99,
            basis_vector(1),
        ),
    ]
    categories = ("landscape", "bird", "city", "ocean", "flower", "architecture")
    for number in range(3, 51):
        category = categories[(number - 3) % len(categories)]
        fixtures.append(
            ImageFixture(
                UUID(f"10000000-0000-4000-8000-{number:012d}"),
                f"seed-unrelated-{number:02d}",
                (
                    f"https://images.unsplash.com/{_PHOTO_IDS[(number - 1) % len(_PHOTO_IDS)]}"
                    f"?auto=format&fit=crop&w=1200&q=80&seed={number}"
                ),
                category,
                category,
                ["seeded", "unrelated", category],
                f"A deterministic seeded {category} image unrelated to fox retrieval.",
                0.97,
                basis_vector(number - 1),
            )
        )
    return fixtures


POST_FIXTURES = (
    (
        FOX_POST_ID,
        "red fox",
        "Wildlife profile: the red fox, scientifically known as Vulpes vulpes.",
        basis_vector(0),
    ),
    (
        FORCED_FOX_POST_ID,
        "fox",
        "A fox story used to prove that a forced wolf candidate is rejected.",
        basis_vector(0),
    ),
    (
        ZERO_MATCH_POST_ID,
        "spacecraft",
        "A deep-space spacecraft traveling beyond the solar system.",
        basis_vector(DIMENSION - 1),
    ),
)

EVAL_LABELS = {
    FOX_POST_ID: FOX_IMAGE_ID,
    ZERO_MATCH_POST_ID: None,
}
