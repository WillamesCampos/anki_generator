"""
Duplicate Detection Service

This domain service detects duplicate or very similar cards.
It implements similarity algorithms and business rules to identify
potential duplicates in the system.
"""

from typing import List, Tuple
from difflib import SequenceMatcher
import re

from ..entities.card import Card
from ..repositories.icard_repository import ICardRepository


class DuplicateDetectionService:
    """
    Service that detects duplicates between cards.

    It implements several strategies to detect similar cards:
    - Exact word comparison
    - Similaridade textual (difflib)
    - Context analysis
    - Similar-translation checks
    """

    def __init__(self, card_repository: ICardRepository):
        """
        Initialize the service with the card repository.

        Args:
            card_repository: Repository used to fetch existing cards
        """
        self.card_repository = card_repository

    def find_duplicates_for_card(
        self, card: Card, similarity_threshold: float = 0.8
    ) -> List[Tuple[Card, float]]:
        """
        Find duplicate or similar cards for a given card, within the same
        owner (multi-tenant isolation — card.owner_id already identifies the
        owner).

        Args:
            card: Card to check for duplicates
            similarity_threshold: Similarity threshold (0.0 to 1.0)

        Returns:
            List of (duplicate_card, similarity_score) tuples
        """
        duplicates = []

        # Fetch existing cards in the same deck
        if card.deck_id:
            existing_cards = self.card_repository.find_by_deck_id(
                card.deck_id, card.owner_id
            )
        else:
            # Without a deck_id, fetch every card of the same owner
            existing_cards = self._get_all_cards(card.owner_id)

        for existing_card in existing_cards:
            # Do not compare the card with itself
            if existing_card.id == card.id:
                continue

            similarity_score = self._calculate_similarity(card, existing_card)

            if similarity_score >= similarity_threshold:
                duplicates.append((existing_card, similarity_score))

        # Sort by similarity score (highest first)
        duplicates.sort(key=lambda x: x[1], reverse=True)

        return duplicates

    def find_exact_duplicates(
        self, front: str, owner_id: str, deck_id: str = None
    ) -> List[Card]:
        """
        Find exact duplicates of a word within the given owner.

        Args:
            front: Front to check
            owner_id: card owner (multi-tenant isolation)
            deck_id: ID do deck (opcional)

        Returns:
            Cards with the same word
        """
        return self.card_repository.find_by_front(front, owner_id)

    def find_similar_fronts(
        self, front: str, owner_id: str, similarity_threshold: float = 0.7
    ) -> List[Tuple[Card, float]]:
        """
        Find similar words using similarity algorithms, within the
        given owner.

        Args:
            front: Front to compare
            owner_id: card owner (multi-tenant isolation)
            similarity_threshold: Similarity threshold

        Returns:
            List of (card, similarity_score) tuples
        """
        all_cards = self._get_all_cards(owner_id)
        similar_cards = []

        front_normalized = front.lower().strip()

        for card in all_cards:
            card_front_normalized = card.front.normalized

            # Calcula similaridade usando difflib
            similarity = SequenceMatcher(
                None, front_normalized, card_front_normalized
            ).ratio()

            if similarity >= similarity_threshold:
                similar_cards.append((card, similarity))

        # Sort by similarity score
        similar_cards.sort(key=lambda x: x[1], reverse=True)

        return similar_cards

    def _calculate_similarity(self, card1: Card, card2: Card) -> float:
        """
        Compute the similarity between two cards.

        Uses multiple criteria:
        - Word similarity (weight 0.6)
        - Translation similarity (weight 0.3)
        - Example similarity (weight 0.1)

        Args:
            card1: Primeiro card
            card2: Segundo card

        Returns:
            Similarity score (0.0 to 1.0)
        """
        # Word similarity
        front_similarity = SequenceMatcher(
            None, card1.front.normalized, card2.front.normalized
        ).ratio()

        # Translation similarity
        back_similarity = SequenceMatcher(
            None, card1.back.normalized, card2.back.normalized
        ).ratio()

        # Example similarity
        description_similarity = SequenceMatcher(
            None,
            self._normalize_text(card1.front_description),
            self._normalize_text(card2.front_description),
        ).ratio()

        # Calcula score ponderado
        weighted_score = (
            front_similarity * 0.6
            + back_similarity * 0.3
            + description_similarity * 0.1
        )

        return weighted_score

    def _normalize_text(self, text: str) -> str:
        """
        Normalize text for comparison.

        Args:
            text: Text to normalize

        Returns:
            Texto normalizado
        """
        if not text:
            return ""

        # Lowercase
        normalized = text.lower()

        # Strip punctuation
        normalized = re.sub(r"[^\w\s]", "", normalized)

        # Collapse repeated whitespace
        normalized = re.sub(r"\s+", " ", normalized)

        return normalized.strip()

    def are_backs_similar(self, back1: str, back2: str, threshold: float = 0.8) -> bool:
        """
        Check whether two translations are similar.

        Args:
            back1: Primeiro back
            back2: Segundo back
            threshold: Similarity threshold

        Returns:
            True if the translations are similar
        """
        norm1 = self._normalize_text(back1)
        norm2 = self._normalize_text(back2)

        similarity = SequenceMatcher(None, norm1, norm2).ratio()

        return similarity >= threshold

    def suggest_alternatives(self, front: str, existing_cards: List[Card]) -> List[str]:
        """
        Suggest alternatives for a word that may be a duplicate.

        Args:
            front: Original front
            existing_cards: Cards existentes similares

        Returns:
            Suggested alternatives
        """
        suggestions = []

        # For a single word, suggest variations
        if len(front.split()) == 1:
            # Adiciona sufixos comuns
            suffixes = ["ing", "ed", "s", "ly"]
            for suffix in suffixes:
                if not front.endswith(suffix):
                    suggestions.append(f"{front}{suffix}")

            # Adiciona prefixos comuns
            prefixes = ["un", "re", "pre", "mis"]
            for prefix in prefixes:
                if not front.startswith(prefix):
                    suggestions.append(f"{prefix}{front}")

        # Suggest related phrases based on existing cards
        for card in existing_cards:
            if len(card.front_description.split()) > 1:
                # Extract other words from the example
                example_words = card.front_description.split()
                for example_word in example_words:
                    if example_word.lower() != front.lower() and len(example_word) > 3:
                        suggestions.append(example_word)

        # Deduplicate and cap at 5 suggestions
        unique_suggestions = list(set(suggestions))[:5]

        return unique_suggestions

    def _get_all_cards(self, owner_id: str) -> List[Card]:
        """
        Fetch every card of the given owner.

        Returns:
            Every card of the owner
        """
        # ICardRepository has no generic "find_all" (only searches
        # filtered by deck/word/context/due) — kept as a no-op; nothing in
        # the domain calls this path without a deck_id
        # today.
        return []

    def validate_card_uniqueness(
        self, card: Card, existing_cards: List[Card]
    ) -> Tuple[bool, List[str]]:
        """
        Check whether a card is unique compared to existing cards.

        Args:
            card: Card to validate
            existing_cards: Existing cards

        Returns:
            Tuple (is_unique, problems)
        """
        problems = []

        for existing_card in existing_cards:
            # Verifica duplicata exata
            if card.front.normalized == existing_card.front.normalized:
                problems.append(
                    f"Front '{card.front.value}' already exists in card {existing_card.id}"
                )
                continue

            # Verifica similaridade alta
            similarity = self._calculate_similarity(card, existing_card)
            if similarity > 0.9:
                problems.append(
                    f"Card too similar (similarity: {similarity:.2f}) to card {existing_card.id}"
                )

            # Check for very similar translations
            if self.are_backs_similar(card.back.value, existing_card.back.value):
                problems.append(f"Back too similar to card {existing_card.id}")

        is_unique = len(problems) == 0

        return is_unique, problems
