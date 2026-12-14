import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { fetchDueCards } from "../api/cards";
import { fetchDeck } from "../api/decks";
import { createReview } from "../api/reviews";
import { colors } from "../tokens/tokens";
import StudySessionPage from "./StudySessionPage";

vi.mock("../api/cards", () => ({
  fetchDueCards: vi.fn(),
}));

vi.mock("../api/decks", () => ({
  fetchDeck: vi.fn(),
}));

vi.mock("../api/reviews", () => ({
  createReview: vi.fn(),
}));

const DECK = { id: "deck-1", title: "Technical English" };

function buildCard(overrides) {
  return {
    id: "card-1",
    front: "network",
    back: "connected computers",
    front_description: "The network is stable.",
    back_description: "Connected computers sharing data.",
    ...overrides,
  };
}

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/decks/deck-1/study"]}>
      <Routes>
        <Route path="/decks/:deckId/study" element={<StudySessionPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("study session", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchDeck.mockResolvedValue(DECK);
  });

  test("empty state when the deck has no due cards", async () => {
    fetchDueCards.mockResolvedValue({ results: [] });
    renderPage();

    expect(await screen.findByText("No cards due in this deck right now.")).toBeInTheDocument();
  });

  test("full flow: reveals the answer, rates and advances to the next card", async () => {
    const user = userEvent.setup();
    const cardOne = buildCard({ id: "card-1", front: "network" });
    const cardTwo = buildCard({ id: "card-2", front: "database", back: "a place to store data" });
    fetchDueCards.mockResolvedValue({ results: [cardOne, cardTwo] });
    createReview.mockResolvedValue({});

    renderPage();

    expect(await screen.findByRole("heading", { name: "network" })).toBeInTheDocument();
    expect(screen.getByText("Card 1 of 2")).toBeInTheDocument();
    expect(screen.queryByText("connected computers")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Show answer" }));

    expect(screen.getByText("connected computers")).toBeInTheDocument();
    expect(screen.getByText("The network is stable.")).toBeInTheDocument();

    const expectedRatings = [
      ["Again", "again"],
      ["Hard", "hard"],
      ["Good", "good"],
      ["Easy", "easy"],
    ];

    expectedRatings.forEach(([label, rating]) => {
      const button = screen.getByRole("button", { name: label });
      expect(button).toHaveClass("ui-button", "ui-button--secondary");
      expect(button).toHaveAttribute("data-rating", rating);
    });

    await user.click(screen.getByRole("button", { name: "Good" }));

    await waitFor(() => {
      expect(createReview).toHaveBeenCalledWith("card-1", "good");
    });

    expect(await screen.findByRole("heading", { name: "database" })).toBeInTheDocument();
    expect(screen.getByText("Card 2 of 2")).toBeInTheDocument();
    expect(screen.queryByText("a place to store data")).not.toBeInTheDocument();
  });

  test("rating the last card shows the end-of-session screen", async () => {
    const user = userEvent.setup();
    fetchDueCards.mockResolvedValue({ results: [buildCard()] });
    createReview.mockResolvedValue({});

    renderPage();

    await screen.findByRole("heading", { name: "network" });
    await user.click(screen.getByRole("button", { name: "Show answer" }));
    await user.click(screen.getByRole("button", { name: "Easy" }));

    expect(await screen.findByRole("heading", { name: "Session complete" })).toBeInTheDocument();
    expect(screen.getByText("You reviewed 1 card in this deck.")).toBeInTheDocument();

    const backLinks = screen.getAllByRole("link", { name: "Back to deck" });
    expect(backLinks).toHaveLength(2);
    backLinks.forEach((link) => expect(link).toHaveAttribute("href", "/decks/deck-1"));
  });

  test("exposes the four semantic rating colors", () => {
    expect(colors.ratingAgain).toBe("rgb(220, 38, 38)");
    expect(colors.ratingHard).toBe("rgb(245, 158, 11)");
    expect(colors.ratingGood).toBe("rgb(37, 99, 235)");
    expect(colors.ratingEasy).toBe("rgb(21, 128, 61)");
  });
});
