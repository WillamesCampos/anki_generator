import { Link } from "react-router-dom";

import { fetchDecks } from "../api/decks";
import { useApiResource } from "../api/hooks";
import Button from "../components/ui/Button";
import Card from "../components/ui/Card";
import "./DeckManagement.css";

function collectionItems(response) {
  return response?.results ?? response ?? [];
}

export default function DeckListPage() {
  const { data, error, loading } = useApiResource(fetchDecks, []);
  const decks = collectionItems(data);

  return (
    <section className="deck-page">
      <header className="deck-page__header">
        <div>
          <p className="deck-page__eyebrow">Management</p>
          <h1 className="deck-page__title">Your decks</h1>
        </div>
        <Button as={Link} to="/decks/new">New deck</Button>
      </header>

      {loading && <p>Loading decks…</p>}
      {!loading && error && (
        <p role="alert">
          {error.status === 403 ? error.message : "Could not load your decks."}
        </p>
      )}

      {!loading && !error && decks.length === 0 && (
        <Card title="No decks here">
          <p className="deck-page__empty-text">You have not created any decks yet.</p>
          <Button as={Link} to="/decks/new">Create your first deck</Button>
        </Card>
      )}

      {!loading && !error && decks.length > 0 && (
        <div className="deck-page__grid">
          {decks.map((deck) => (
            <Card key={deck.id} title={deck.title}>
              <p className="deck-page__description">
                {deck.description || "No description."}
              </p>
              <div className="deck-page__card-actions">
                <Button
                  as={Link}
                  variant="secondary"
                  to={`/decks/${deck.id}`}
                  aria-label={`Open deck ${deck.title}`}
                >
                  Open deck
                </Button>
                <Button
                  as={Link}
                  to={`/decks/${deck.id}/study`}
                  aria-label={`Study deck ${deck.title}`}
                >
                  Study
                </Button>
              </div>
            </Card>
          ))}
        </div>
      )}
    </section>
  );
}
