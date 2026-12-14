"""
Multi-tenant seed command for local development.

Synchronous entrypoint, no event loop (repositories run on `pymongo`). Cards
are inserted in bulk via `CardRepository.save_many` (pymongo `insert_many`)
instead of one `insert_one` per document — cards are the seed's real volume
(up to `CARDS_PER_DECK` per deck); categories, decks and reviews are few per
user and are inserted sequentially with no noticeable cost.

Uso:
    poetry run python manage.py seed_decks
    poetry run python manage.py seed_decks --reset
"""

import os
import random
from datetime import datetime, timedelta, timezone
from typing import List

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from apps.accounts.models import User
from apps.decks.domain.entities.card import Card
from apps.decks.domain.entities.card_review import CardReview
from apps.decks.domain.entities.category import Category
from apps.decks.domain.entities.deck import Deck
from apps.decks.domain.services import scheduling_service
from apps.decks.domain.value_objects.translation import Translation
from apps.decks.domain.value_objects.word import Word
from apps.decks.infrastructure.mongodb_connection import ensure_mongodb_connection
from apps.decks.infrastructure.repositories.card_repository import CardRepository
from apps.decks.infrastructure.repositories.card_review_repository import (
    CardReviewRepository,
)
from apps.decks.infrastructure.repositories.category_repository import (
    CategoryRepository,
)
from apps.decks.infrastructure.repositories.deck_repository import DeckRepository

SEED_USERNAMES = ["seed_ana", "seed_bruno", "seed_carla"]

# Fixed dev password for seeded users — only for testing e-mail/password
# login (`POST /api/v1/auth/login/`) locally without real Google
# credentials. Documented in frontend/README.md. Comes from an env var
# (never hardcoded) — see `SEED_PASSWORD` in
# `config.example.env`/`django/.env` e no job `backend-test` do CI.
SEED_PASSWORD = os.environ["SEED_PASSWORD"]

# Realistic title + description per deck, not a generic "Category — Deck N"
# pattern: the home page shows these as the friendly identifier of the
# "last studied deck", which a repetitive title cannot serve.
DECK_CATALOG = {
    "Programming": [
        (
            "Data Structures",
            "Core vocabulary for arrays, linked lists, stacks and queues.",
        ),
        (
            "Design Patterns",
            "Terms and concepts from the design patterns used in day-to-day development.",
        ),
    ],
    "Travel": [
        (
            "Airport and Check-in",
            "Phrases and vocabulary for boarding, luggage and check-in on international trips.",
        ),
        (
            "Lodging and Transport",
            "Vocabulary for booking hotels, asking for directions and using public transport.",
        ),
    ],
}

CATEGORY_NAMES = list(DECK_CATALOG.keys())

CARDS_PER_DECK = 4

WORD_BANK = [
    ("algorithm", "a step-by-step procedure for solving a problem"),
    ("database", "an organized collection of stored data"),
    ("keyboard", "a set of keys used to type into a computer"),
    ("network", "a group of connected computers that share data"),
    ("function", "a reusable block of code that performs a task"),
    ("variable", "a named location that stores a value"),
    ("compiler", "a program that translates source code into machine code"),
    ("server", "a computer that provides data or services to clients"),
]

RATINGS = ["again", "hard", "good", "easy"]

# Distant past, recent past and future — covers the date variety the seed
# needs for realistic demos.
REVIEW_OFFSETS_DAYS = [-14, -3, 5]

SEEDED_COLLECTIONS = ("cards", "decks", "categories", "card_reviews")


class Command(BaseCommand):
    help = "Populate the database with multi-tenant development data (users/decks/categories/cards/reviews)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset",
            action="store_true",
            help="Remove previously seeded data (owned by seed users) before recreating it.",
        )

    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError(
                "seed_decks refuses to run unless DEBUG=True (production safeguard)."
            )

        self._run(reset=options["reset"])
        self.stdout.write(self.style.SUCCESS("Seed finished."))

    def _run(self, reset: bool) -> None:
        ensure_mongodb_connection()

        users = self._get_or_create_seed_users()

        if reset:
            self._reset_seed_data(users)

        for user in users:
            self._seed_for_user(user)

    def _get_or_create_seed_users(self) -> List[User]:
        users = []
        for username in SEED_USERNAMES:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={"email": f"{username}@seed.local"},
            )
            # `get_or_create` does not go through `set_password()` — without
            # this the user ends up with `password=""`. `has_usable_password()`
            # does NOT catch that: it only checks the special marker set by
            # `set_unusable_password()`, and an empty string is not that
            # marker (`is_password_usable("")` returns `True`). So always set
            # it, unconditionally — idempotent, with negligible rehash cost
            # for 3 users.
            user.set_password(SEED_PASSWORD)
            user.save(update_fields=["password"])
            users.append(user)
        return users

    def _reset_seed_data(self, users: List[User]) -> None:
        mongodb_manager = ensure_mongodb_connection()
        owner_ids = [str(user.id) for user in users]

        for collection_name in SEEDED_COLLECTIONS:
            collection = mongodb_manager.get_collection(collection_name)
            collection.delete_many({"owner_id": {"$in": owner_ids}})

    def _seed_for_user(self, user: User) -> None:
        owner_id = str(user.id)

        category_repo = CategoryRepository()
        deck_repo = DeckRepository()
        card_repo = CardRepository()
        review_repo = CardReviewRepository()

        categories = self._create_categories(category_repo, owner_id)
        decks = self._create_decks(deck_repo, owner_id, categories)

        for deck in decks:
            self._seed_deck_cards(card_repo, review_repo, deck, owner_id)

    def _create_categories(
        self, category_repo: CategoryRepository, owner_id: str
    ) -> List[Category]:
        new_categories = [
            Category(name=name, owner_id=owner_id) for name in CATEGORY_NAMES
        ]
        return [category_repo.save(category) for category in new_categories]

    def _create_decks(
        self, deck_repo: DeckRepository, owner_id: str, categories: List[Category]
    ) -> List[Deck]:
        new_decks = [
            Deck(
                title=title,
                description=description,
                owner_id=owner_id,
                category_id=category.id,
            )
            for category in categories
            for title, description in DECK_CATALOG[category.name]
        ]
        return [deck_repo.save(deck) for deck in new_decks]

    def _seed_deck_cards(
        self,
        card_repo: CardRepository,
        review_repo: CardReviewRepository,
        deck: Deck,
        owner_id: str,
    ) -> None:
        deck_tag = deck.title.split(" ")[0].lower()
        sampled_words = random.sample(WORD_BANK, k=CARDS_PER_DECK)
        new_cards = [
            self._build_card(owner_id, deck.id, deck_tag, front, back)
            for front, back in sampled_words
        ]

        cards = card_repo.save_many(new_cards)

        for card in cards:
            self._seed_reviews_for_card(card_repo, review_repo, card, owner_id)

    def _build_card(
        self, owner_id: str, deck_id, tag: str, front: str, back: str
    ) -> Card:
        return Card(
            front=Word(front),
            back=Translation(back),
            front_description=f"This is an example sentence using {front}.",
            back_description=f"The back of this card reads: {back}.",
            owner_id=owner_id,
            deck_id=deck_id,
            tags=[tag],
        )

    def _seed_reviews_for_card(
        self,
        card_repo: CardRepository,
        review_repo: CardReviewRepository,
        card: Card,
        owner_id: str,
    ) -> None:
        now = datetime.now(timezone.utc)

        for days_offset in REVIEW_OFFSETS_DAYS:
            reviewed_at = now + timedelta(days=days_offset)
            rating = random.choice(RATINGS)

            scheduling_service.review_card(card, rating, reviewed_at=reviewed_at)
            review_repo.save(self._build_review(card, owner_id, rating, reviewed_at))

        card_repo.update(card)

    def _build_review(
        self, card: Card, owner_id: str, rating: str, reviewed_at: datetime
    ) -> CardReview:
        return CardReview(
            card_id=card.id,
            owner_id=owner_id,
            rating=rating,
            reviewed_at=reviewed_at,
            stability_after=card.stability,
            difficulty_after=card.difficulty,
            due_at_after=card.due_at,
            deck_id=card.deck_id,
        )
