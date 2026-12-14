import { useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { fetchCardCount } from "../api/cards";
import { deleteDeck, fetchDeck, fetchDeckStatistics, updateDeck } from "../api/decks";
import RatingDistributionChart from "../components/charts/RatingDistributionChart";
import DeckForm from "../components/decks/DeckForm";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import ConfirmDialog from "../components/ui/ConfirmDialog";
import "./DeckManagement.css";
import "./DeckDetailPage.css";
const EMPTY_DISTRIBUTION = { again: 0, hard: 0, good: 0, easy: 0 };

function requestError(error, fallback) {
  return error?.status === 403 ? error.message : fallback;
}

export default function DeckDetailPage() {
  const { deckId } = useParams();
  const navigate = useNavigate();
  const [deck, setDeck] = useState(null);
  const [cardCount, setCardCount] = useState(null);
  const [ratingDistribution, setRatingDistribution] = useState(EMPTY_DISTRIBUTION);
  const [deckLoading, setDeckLoading] = useState(true);
  const [countLoading, setCountLoading] = useState(true);
  const [statisticsLoading, setStatisticsLoading] = useState(true);
  const [deckError, setDeckError] = useState("");
  const [countError, setCountError] = useState("");
  const [statisticsError, setStatisticsError] = useState("");
  const [actionError, setActionError] = useState("");
  const [editingDeck, setEditingDeck] = useState(false);
  const [confirmingDeletion, setConfirmingDeletion] = useState(false);
  const [deleting, setDeleting] = useState(false);

  useEffect(() => {
    let cancelled = false;

    fetchDeck(deckId)
      .then((response) => {
        if (!cancelled) setDeck(response);
      })
      .catch((error) => {
        if (!cancelled) setDeckError(requestError(error, "Could not load the deck."));
      })
      .finally(() => {
        if (!cancelled) setDeckLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [deckId]);

  useEffect(() => {
    let cancelled = false;

    fetchDeckStatistics(deckId)
      .then((response) => {
        if (!cancelled) {
          setRatingDistribution({
            ...EMPTY_DISTRIBUTION,
            ...response.rating_distribution,
          });
        }
      })
      .catch(() => {
        if (!cancelled) {
          setStatisticsError("Could not load the deck statistics.");
        }
      })
      .finally(() => {
        if (!cancelled) setStatisticsLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [deckId]);

  useEffect(() => {
    let cancelled = false;

    fetchCardCount(deckId)
      .then((response) => {
        if (!cancelled) setCardCount(response.count);
      })
      .catch((error) => {
        if (!cancelled) {
          setCountError(requestError(error, "Could not load the card count."));
        }
      })
      .finally(() => {
        if (!cancelled) setCountLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [deckId]);

  async function handleDeckUpdate(payload) {
    const updatedDeck = await updateDeck(deckId, payload);
    setDeck(updatedDeck);
    setEditingDeck(false);
  }

  async function handleConfirmDeletion() {
    setDeleting(true);
    setActionError("");

    try {
      await deleteDeck(deckId);
      navigate("/decks");
    } catch (error) {
      setActionError(requestError(error, "Could not delete the deck."));
      setConfirmingDeletion(false);
    } finally {
      setDeleting(false);
    }
  }

  if (deckLoading) return <p>Loading deck…</p>;
  if (deckError) return <p role="alert">{deckError}</p>;
  if (!deck) return null;

  return (
    <section className="deck-page deck-detail">
      <header className="deck-page__header">
        <div>
          <p className="deck-page__eyebrow">Deck details</p>
          <h1 className="deck-page__title">{deck.title}</h1>
        </div>
        <div className="deck-detail__header-actions">
          <Button as={Link} variant="secondary" to="/decks">Back</Button>
          <Button as={Link} to={`/decks/${deckId}/study`}>Study</Button>
          <Button
            variant="secondary"
            onClick={() => setEditingDeck((current) => !current)}
          >
            {editingDeck ? "Cancel editing" : "Edit deck"}
          </Button>
          <Button onClick={() => setConfirmingDeletion(true)}>Delete deck</Button>
        </div>
      </header>

      {actionError && <p className="deck-detail__error" role="alert">{actionError}</p>}

      {editingDeck ? (
        <Card title="Edit deck">
          <DeckForm
            initialDeck={deck}
            submitLabel="Save changes"
            onSubmit={handleDeckUpdate}
          />
        </Card>
      ) : (
        <Card title="About this deck">
          <p className="deck-detail__description">{deck.description || "No description."}</p>
          <p className="deck-detail__meta">
            Daily goal: {deck.daily_review_goal ?? "not set"}
          </p>
        </Card>
      )}

      <section className="deck-detail__cards" aria-labelledby="cards-title">
        <div className="deck-detail__section-heading">
          <div>
            <p className="deck-page__eyebrow">Content</p>
            <h2 id="cards-title">Cards</h2>
          </div>
          <Button as={Link} to={`/decks/${deckId}/cards`}>View all cards</Button>
        </div>

        <Card title="Card count">
          {countLoading && <p>Loading count…</p>}
          {!countLoading && countError && <p role="alert">{countError}</p>}
          {!countLoading && !countError && (
            <p className="deck-detail__count">
              {cardCount} {cardCount === 1 ? "card" : "cards"}
            </p>
          )}
        </Card>
      </section>

      <section className="deck-detail__statistics" aria-labelledby="statistics-title">
        <div className="deck-detail__section-heading">
          <div>
            <p className="deck-page__eyebrow">Study history</p>
            <h2 id="statistics-title">Statistics</h2>
          </div>
        </div>

        <Card title="Deck ratings">
          {statisticsLoading && <p>Loading statistics…</p>}
          {!statisticsLoading && statisticsError && <p role="alert">{statisticsError}</p>}
          {!statisticsLoading && !statisticsError && (
            <RatingDistributionChart
              distribution={ratingDistribution}
              ariaLabel="Deck rating distribution"
              summaryId="deck-rating-summary"
              datasetLabel="Reviews by rating"
            />
          )}
        </Card>
      </section>

      <ConfirmDialog
        open={confirmingDeletion}
        title="Delete deck"
        message={`The deck “${deck.title}” and its cards will no longer appear in your list.`}
        onConfirm={handleConfirmDeletion}
        onCancel={() => setConfirmingDeletion(false)}
        loading={deleting}
      />
    </section>
  );
}
