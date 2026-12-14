"""
Anki-compatible `.apkg` deck generation, with gTTS audio.

Refactored from the original standalone generator script: what used to be a
hardcoded card list is now a parameterized function, reused by this
microservice's export endpoint. The Django integration (contract, cache,
circuit breaker) lives in the Django app — this module is only the generation
logic.
"""

import hashlib
import shutil
import uuid
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from genanki import Deck, Model, Note, Package, guid_for
from gtts import gTTS

# Package format version (model fields/template). Bump it together with
# `MODEL_ID` if the template or fields change — Django includes an equivalent
# constant in the content hash to invalidate old exports.
EXPORT_FORMAT_VERSION = 1

# ID of the "Anki Generator Card Model" note type: fixed, so reimporting a
# deck updates its notes instead of creating a new note type on every export.
# Range recommended by genanki: [1 << 30, 1 << 31).
MODEL_ID = 1_607_392_319

CARD_MODEL_FIELDS = [
    {"name": "Front"},
    {"name": "Back"},
    {"name": "FrontDescription"},
    {"name": "BackDescription"},
    {"name": "Notes"},
    {"name": "Audio"},
]

CARD_MODEL_TEMPLATE = [
    {
        "name": "Card 1",
        # Real bug found testing in Anki desktop: both descriptions showed up
        # only on the back, revealing the answer too early — FrontDescription
        # belongs to the front of the card and BackDescription to the back.
        "qfmt": """
            {{Front}}<br>{{Audio}}<br><br>
            <b>Front description:</b> {{FrontDescription}}
        """,
        "afmt": """
            <b>Back:</b> {{Back}}<br><br>
            <b>Back description:</b> {{BackDescription}}<br><br>
            <b>Notes:</b> {{Notes}}
        """,
    }
]


@dataclass
class CardInput:
    id: str
    front: str
    back: str
    front_description: str
    back_description: str
    notes: str = ""


def _audio_filename(front: str) -> str:
    """Deterministic name from the front text (and the fixed TTS language) —
    reimporting the same text does not pile up orphan media files."""
    return f"tts_{hashlib.sha1(front.encode()).hexdigest()}.mp3"


def stable_deck_id(deck_id: str) -> int:
    """Anki deck ID derived deterministically from the deck UUID: the same deck
    always gets the same ID, so reimporting updates the existing deck. Range
    `[1 << 30, 1 << 31)` recommended by genanki; 2^30 values make collisions
    between one user's decks negligible."""
    digest = hashlib.sha256(str(deck_id).encode()).digest()
    return (1 << 30) + int.from_bytes(digest[:8], "big") % (1 << 30)


def _build_model() -> Model:
    return Model(
        MODEL_ID,
        "Anki Generator Card Model",
        fields=CARD_MODEL_FIELDS,
        templates=CARD_MODEL_TEMPLATE,
    )


def generate_deck_package(
    deck_id: str,
    deck_title: str,
    cards: list[CardInput],
    output_dir: Path,
) -> Path:
    """
    Build an `.apkg` package with audio for each card and return the file path.

    Args:
        deck_id: UUID of the source deck — the Anki deck ID is derived from
            it and stays stable across exports.
        deck_title: deck title in Anki.
        cards: cards to include in the deck (must not be empty).
        output_dir: base directory. Each call creates its own working
            directory inside it (`<output_dir>/<uuid>/`) — the caller must
            remove it (`shutil.rmtree(path.parent)`) after using the file.
            On failure, the directory is removed here.

    Returns:
        Path of the `.apkg`, inside the call's working directory.

    Raises:
        ValueError: se `cards` estiver vazio.
    """
    if not cards:
        raise ValueError("cards cannot be empty")

    # One directory per call: two exports — even of decks with the same title —
    # never share a file.
    work_dir = output_dir / uuid.uuid4().hex
    audio_dir = work_dir / "audio"
    audio_dir.mkdir(parents=True)

    try:
        return _build_package(deck_id, deck_title, cards, work_dir, audio_dir)
    except BaseException:
        shutil.rmtree(work_dir, ignore_errors=True)
        raise


def _build_package(
    deck_id: str,
    deck_title: str,
    cards: list[CardInput],
    work_dir: Path,
    audio_dir: Path,
) -> Path:
    model = _build_model()
    deck = Deck(stable_deck_id(deck_id), deck_title)
    media_files: list[str] = []
    generated_audio: set[str] = set()

    for card in cards:
        audio_filename = _audio_filename(card.front)
        audio_path = audio_dir / audio_filename

        # Same front text => same file: a single network call and no duplicate
        # media in the package.
        if audio_filename not in generated_audio:
            tts = gTTS(card.front, lang="en", tld="com")
            tts.save(str(audio_path))
            media_files.append(str(audio_path))
            generated_audio.add(audio_filename)

        note = Note(
            model=model,
            guid=guid_for(card.id),
            fields=[
                card.front,
                card.back,
                card.front_description,
                card.back_description,
                card.notes,
                f"[sound:{audio_filename}]",
            ],
        )
        deck.add_note(note)

    safe_title = "".join(c if c.isalnum() else "_" for c in deck_title.lower())
    output_path = work_dir / f"{safe_title}_{datetime.now().strftime('%d-%m-%Y')}.apkg"
    Package(deck, media_files).write_to_file(str(output_path))

    return output_path
