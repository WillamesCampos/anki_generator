import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { fetchDueCards } from "../api/cards";
import { fetchDeck } from "../api/decks";
import { createReview } from "../api/reviews";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import "./StudySessionPage.css";

const RATINGS = [
  { value: "again", label: "Again" },
  { value: "hard", label: "Hard" },
  { value: "good", label: "Good" },
  { value: "easy", label: "Easy" },
];

function requestError(error, fallback) {
  return error?.status === 403 ? error.message : fallback;
}

export default function StudySessionPage() {
  const { deckId } = useParams();
  const [deck, setDeck] = useState(null);
  const [cards, setCards] = useState([]);
  const [currentIndex, setCurrentIndex] = useState(0);
  const [revealed, setRevealed] = useState(false);
  const [reviewedCount, setReviewedCount] = useState(0);
  const [sessionComplete, setSessionComplete] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  // Fetch the deck's due cards once, on mount — no persisted session:
  // reopening the screen always starts over with the cards due at that
  // moment.
  useEffect(() => {
    let cancelled = false;

    Promise.all([fetchDeck(deckId), fetchDueCards(deckId)])
      .then(([deckResponse, cardsResponse]) => {
        if (cancelled) return;
        setDeck(deckResponse);
        setCards(cardsResponse?.results ?? cardsResponse ?? []);
      })
      .catch((requestErr) => {
        if (!cancelled) {
          setError(requestError(requestErr, "Could not load the study session."));
        }
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [deckId]);

  async function handleRate(rating) {
    const currentCard = cards[currentIndex];
    setSubmitting(true);
    setError("");

    try {
      await createReview(currentCard.id, rating);
      setReviewedCount((count) => count + 1);

      if (currentIndex + 1 >= cards.length) {
        setSessionComplete(true);
      } else {
        setCurrentIndex((index) => index + 1);
        setRevealed(false);
      }
    } catch (requestErr) {
      setError(requestError(requestErr, "Could not record the rating."));
    } finally {
      setSubmitting(false);
    }
  }

  if (loading) return <p>Loading study session…</p>;
  if (error && cards.length === 0) return <p role="alert">{error}</p>;
  if (!deck) return null;

  const total = cards.length;

  return (
    <section className="deck-page study-session">
      <header className="deck-page__header">
        <div>
          <p className="deck-page__eyebrow">Study session</p>
          <h1 className="deck-page__title">{deck.title}</h1>
        </div>
        <Button as={Link} variant="secondary" to={`/decks/${deckId}`}>
          Back to deck
        </Button>
      </header>

      {error && <p className="study-session__error" role="alert">{error}</p>}

      {total === 0 && (
        <Card title="Nothing here right now">
          <p className="study-session__empty-text">
            No cards due in this deck right now.
          </p>
        </Card>
      )}

      {total > 0 && sessionComplete && (
        <Card title="Session complete">
          <p className="study-session__summary">
            You reviewed {reviewedCount} {reviewedCount === 1 ? "card" : "cards"} in this deck.
          </p>
          <Button as={Link} to={`/decks/${deckId}`}>Back to deck</Button>
        </Card>
      )}

      {total > 0 && !sessionComplete && (
        <>
          <p className="study-session__progress" aria-live="polite">
            Card {currentIndex + 1} of {total}
          </p>

          <Card title={cards[currentIndex].front}>
            {!revealed && (
              <Button onClick={() => setRevealed(true)}>Show answer</Button>
            )}

            {revealed && (
              <>
                <p className="study-session__back">{cards[currentIndex].back}</p>
                <p className="study-session__description">
                  {cards[currentIndex].front_description}
                </p>
                <p className="study-session__description">
                  {cards[currentIndex].back_description}
                </p>

                <div className="study-session__ratings">
                  {RATINGS.map(({ value, label }) => (
                    <Button
                      key={value}
                      variant="secondary"
                      data-rating={value}
                      disabled={submitting}
                      onClick={() => handleRate(value)}
                    >
                      {label}
                    </Button>
                  ))}
                </div>
              </>
            )}
          </Card>
        </>
      )}
    </section>
  );
}
