"""
Card Quality Service

This domain service evaluates the quality of generated cards, applying
business rules to make sure cards meet the expected quality
standards.
"""

from typing import List, Tuple, Dict
from dataclasses import dataclass
from enum import Enum

from ..entities.card import Card


class QualityLevel(Enum):
    """
    Quality levels for a card.
    """

    EXCELLENT = "excellent"  # Qualidade excelente
    GOOD = "good"  # Qualidade boa
    FAIR = "fair"  # Acceptable quality
    POOR = "poor"  # Qualidade ruim
    INVALID = "invalid"  # Invalid card


@dataclass
class QualityReport:
    """
    Quality report for a card.
    """

    card: Card
    overall_score: float
    quality_level: QualityLevel
    issues: List[str]
    suggestions: List[str]
    metrics: Dict[str, float]


class CardQualityService:
    """
    Card quality evaluation service.

    This service applies several quality criteria:
    - Word length and complexity
    - Translation quality
    - Example suitability
    - Vocabulary diversity
    - Clareza e utilidade
    """

    # Quality settings
    MIN_WORD_LENGTH = 3
    MAX_WORD_LENGTH = 50
    MIN_EXAMPLE_LENGTH = 10
    MAX_EXAMPLE_LENGTH = 200
    MIN_TRANSLATION_LENGTH = 2
    MAX_TRANSLATION_LENGTH = 100

    # Score weights
    WORD_WEIGHT = 0.2
    TRANSLATION_WEIGHT = 0.3
    EXAMPLE_WEIGHT = 0.4
    DIVERSITY_WEIGHT = 0.1

    def evaluate_card(
        self, card: Card, context_cards: List[Card] = None
    ) -> QualityReport:
        """
        Evaluate a card's quality.

        Args:
            card: Card to evaluate
            context_cards: Context cards (for diversity analysis)

        Returns:
            Quality report
        """
        issues = []
        suggestions = []
        metrics = {}

        # Evaluate the word
        word_score, word_issues, word_suggestions = self._evaluate_word(
            card.front.value
        )
        issues.extend(word_issues)
        suggestions.extend(word_suggestions)
        metrics["word_score"] = word_score

        # Evaluate the translation
        translation_score, translation_issues, translation_suggestions = (
            self._evaluate_translation(card.back.value)
        )
        issues.extend(translation_issues)
        suggestions.extend(translation_suggestions)
        metrics["translation_score"] = translation_score

        # Evaluate the example
        example_score, example_issues, example_suggestions = self._evaluate_example(
            card.front_description,
            card.back_description,
        )
        issues.extend(example_issues)
        suggestions.extend(example_suggestions)
        metrics["example_score"] = example_score

        # Evaluate diversity (when there are context cards)
        diversity_score = 1.0
        if context_cards:
            diversity_score = self._evaluate_diversity(card, context_cards)
        metrics["diversity_score"] = diversity_score

        # Calcula score geral
        overall_score = (
            word_score * self.WORD_WEIGHT
            + translation_score * self.TRANSLATION_WEIGHT
            + example_score * self.EXAMPLE_WEIGHT
            + diversity_score * self.DIVERSITY_WEIGHT
        )

        # Determine the quality level
        quality_level = self._determine_quality_level(overall_score, issues)

        return QualityReport(
            card=card,
            overall_score=overall_score,
            quality_level=quality_level,
            issues=issues,
            suggestions=suggestions,
            metrics=metrics,
        )

    def _evaluate_word(self, word: str) -> Tuple[float, List[str], List[str]]:
        """
        Evaluate the word's quality.

        Args:
            word: Word to evaluate

        Returns:
            Tupla (score, issues, suggestions)
        """
        issues = []
        suggestions = []
        score = 1.0

        word_length = len(word)

        # Verifica comprimento
        if word_length < self.MIN_WORD_LENGTH:
            issues.append(f"Word is too short ({word_length} characters)")
            score -= 0.3
        elif word_length > self.MAX_WORD_LENGTH:
            issues.append(f"Word is too long ({word_length} characters)")
            score -= 0.2

        # Check that it only contains letters and spaces
        if not word.replace(" ", "").isalpha():
            issues.append("Word contains invalid characters")
            score -= 0.4

        # Check whether it is too common (very basic words)
        common_words = {
            "the",
            "and",
            "or",
            "but",
            "in",
            "on",
            "at",
            "to",
            "for",
            "of",
            "with",
            "by",
        }
        if word.lower() in common_words:
            issues.append("Word is too common; consider something more specific")
            suggestions.append("Use more specific words that are useful for learning")
            score -= 0.2

        # Check that it is a single word (not an overly long phrase)
        word_count = len(word.split())
        if word_count > 5:
            issues.append("Phrase is too long; consider a shorter word or phrase")
            suggestions.append("Keep the focus on a single word or short phrase")
            score -= 0.3

        return max(0.0, min(1.0, score)), issues, suggestions

    def _evaluate_translation(
        self, translation: str
    ) -> Tuple[float, List[str], List[str]]:
        """
        Evaluate the translation's quality.

        Args:
            translation: Translation to evaluate

        Returns:
            Tupla (score, issues, suggestions)
        """
        issues = []
        suggestions = []
        score = 1.0

        translation_length = len(translation)

        # Verifica comprimento
        if translation_length < self.MIN_TRANSLATION_LENGTH:
            issues.append(f"Translation is too short ({translation_length} characters)")
            score -= 0.4
        elif translation_length > self.MAX_TRANSLATION_LENGTH:
            issues.append(f"Translation is too long ({translation_length} characters)")
            score -= 0.2

        # Check that it only contains valid characters
        if (
            not translation.replace(" ", "")
            .replace(",", "")
            .replace(";", "")
            .replace("(", "")
            .replace(")", "")
            .isalpha()
        ):
            issues.append("Translation contains invalid characters")
            score -= 0.3

        # Check for multiple translations (a good thing)
        if "," in translation or ";" in translation:
            score += 0.1
            suggestions.append(
                "Nice! Multiple translations make the card more valuable"
            )

        # Check whether it is too generic
        generic_translations = {"thing", "something", "item", "object", "element"}
        if any(gen in translation.lower() for gen in generic_translations):
            issues.append("Translation is too generic")
            suggestions.append("Use more specific and precise translations")
            score -= 0.2

        return max(0.0, min(1.0, score)), issues, suggestions

    def _evaluate_example(
        self, original: str, translated: str
    ) -> Tuple[float, List[str], List[str]]:
        """
        Evaluate the example's quality.

        Args:
            original: Original English sentence
            translated: Translation of the sentence

        Returns:
            Tupla (score, issues, suggestions)
        """
        issues = []
        suggestions = []
        score = 1.0

        original_length = len(original)
        translated_length = len(translated)

        # Check the original sentence length
        if original_length < self.MIN_EXAMPLE_LENGTH:
            issues.append(f"Example is too short ({original_length} characters)")
            score -= 0.4
        elif original_length > self.MAX_EXAMPLE_LENGTH:
            issues.append(f"Example is too long ({original_length} characters)")
            score -= 0.2

        # Check the translation length
        if translated_length < self.MIN_EXAMPLE_LENGTH:
            issues.append(
                f"Example translation is too short ({translated_length} characters)"
            )
            score -= 0.3

        # Check whether the example is too generic
        generic_examples = [
            "this is a",
            "that is a",
            "it is a",
            "here is a",
            "there is a",
        ]
        if any(gen in original.lower() for gen in generic_examples):
            issues.append("Example is too generic")
            suggestions.append("Use more specific, contextualized examples")
            score -= 0.3

        # Check whether the example contains the word
        words_in_example = original.lower().split()
        if len(words_in_example) > 0:
            # Check that at least one word of the example is relevant
            # (this would improve with more sophisticated analysis)
            score += 0.1

        return max(0.0, min(1.0, score)), issues, suggestions

    def _evaluate_diversity(self, card: Card, context_cards: List[Card]) -> float:
        """
        Evaluate the card's diversity against the context cards.

        Args:
            card: Card to evaluate
            context_cards: Context cards

        Returns:
            Diversity score (0.0 to 1.0)
        """
        if not context_cards:
            return 1.0

        # Check similarity with other cards
        similar_count = 0
        total_cards = len(context_cards)

        for context_card in context_cards:
            # Check whether the words are too similar
            if card.front.normalized == context_card.front.normalized:
                similar_count += 1
            # Check whether the translations are too similar
            elif card.back.normalized == context_card.back.normalized:
                similar_count += 1

        # Compute the diversity score
        diversity_ratio = 1.0 - (similar_count / total_cards)

        return max(0.0, min(1.0, diversity_ratio))

    def _determine_quality_level(self, score: float, issues: List[str]) -> QualityLevel:
        """
        Determine the quality level from the score and issues.

        Args:
            score: Overall quality score
            issues: Issues found

        Returns:
            Quality level
        """
        if score >= 0.9 and len(issues) == 0:
            return QualityLevel.EXCELLENT
        elif score >= 0.8 and len(issues) <= 1:
            return QualityLevel.GOOD
        elif score >= 0.6 and len(issues) <= 3:
            return QualityLevel.FAIR
        elif score >= 0.4:
            return QualityLevel.POOR
        else:
            return QualityLevel.INVALID

    def batch_evaluate(self, cards: List[Card]) -> List[QualityReport]:
        """
        Evaluate multiple cards in a batch.

        Args:
            cards: Cards to evaluate

        Returns:
            Quality reports
        """
        reports = []

        for i, card in enumerate(cards):
            # Use the other cards as context
            context_cards = cards[:i] + cards[i + 1 :]
            report = self.evaluate_card(card, context_cards)
            reports.append(report)

        return reports

    def get_quality_statistics(self, reports: List[QualityReport]) -> Dict[str, any]:
        """
        Build quality statistics for a list of reports.

        Args:
            reports: Quality reports

        Returns:
            Dictionary with statistics
        """
        if not reports:
            return {}

        total_cards = len(reports)
        scores = [report.overall_score for report in reports]

        quality_levels = {}
        for level in QualityLevel:
            quality_levels[level.value] = len(
                [r for r in reports if r.quality_level == level]
            )

        return {
            "total_cards": total_cards,
            "average_score": sum(scores) / len(scores),
            "min_score": min(scores),
            "max_score": max(scores),
            "quality_distribution": quality_levels,
            "cards_with_issues": len([r for r in reports if r.issues]),
            "average_issues_per_card": sum(len(r.issues) for r in reports)
            / total_cards,
        }
