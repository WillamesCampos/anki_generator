import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { createCard, deleteCard, fetchCardsByDeck, updateCard } from "../api/cards";
import { fetchDeck } from "../api/decks";
import DeckCardsPage from "./DeckCardsPage";

vi.mock("../api/cards", () => ({
  createCard: vi.fn(),
  deleteCard: vi.fn(),
  fetchCardsByDeck: vi.fn(),
  updateCard: vi.fn(),
}));

vi.mock("../api/decks", () => ({
  fetchDeck: vi.fn(),
}));

const DECK = { id: "deck-1", title: "Technical English" };
const CARD = {
  id: "card-1",
  deck_id: "deck-1",
  front: "network",
  back: "connected computers",
  front_description: "The network is stable.",
  back_description: "Connected computers sharing data.",
  tags: ["infra"],
};

function renderPage() {
  return render(
    <MemoryRouter initialEntries={["/decks/deck-1/cards"]}>
      <Routes>
        <Route path="/decks/:deckId/cards" element={<DeckCardsPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("deck cards", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchDeck.mockResolvedValue(DECK);
    fetchCardsByDeck.mockResolvedValue({
      count: 0,
      next: null,
      previous: null,
      results: [],
    });
  });

  test("shows the empty state on the dedicated page", async () => {
    renderPage();

    expect(await screen.findByRole("heading", { name: "Cards in Technical English" })).toBeInTheDocument();
    expect(screen.getByText("This deck has no cards yet.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Back to deck" })).toHaveAttribute(
      "href",
      "/decks/deck-1",
    );
  });

  test("lists cards using the four new fields", async () => {
    fetchCardsByDeck.mockResolvedValue({ count: 1, next: null, previous: null, results: [CARD] });
    renderPage();

    expect(await screen.findByRole("heading", { name: "network" })).toBeInTheDocument();
    expect(screen.getByText("connected computers")).toBeInTheDocument();
    expect(screen.getByText("The network is stable.")).toBeInTheDocument();
    expect(screen.getByText("Connected computers sharing data.")).toBeInTheDocument();
  });

  test("renders the form before the list", async () => {
    fetchCardsByDeck.mockResolvedValue({ count: 1, next: null, previous: null, results: [CARD] });
    renderPage();

    const form = await screen.findByRole("form", { name: "Add card" });
    const listHeading = screen.getByRole("heading", { name: "List" });

    expect(form.compareDocumentPosition(listHeading) & Node.DOCUMENT_POSITION_FOLLOWING).toBeTruthy();
  });

  test("paginates in pages of 10 cards", async () => {
    const user = userEvent.setup();
    const secondCard = { ...CARD, id: "card-11", front: "database" };
    fetchCardsByDeck.mockImplementation((_deckId, page = 1) => Promise.resolve(
      page === 2
        ? { count: 11, next: null, previous: "?page=1", results: [secondCard] }
        : { count: 11, next: "?page=2", previous: null, results: [CARD] },
    ));
    renderPage();

    expect(await screen.findByText("11 cards")).toBeInTheDocument();
    expect(screen.getByText("Page 1 of 2")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Previous" })).toBeDisabled();
    await user.click(screen.getByRole("button", { name: "Next" }));

    expect(await screen.findByRole("heading", { name: "database" })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "network" })).not.toBeInTheDocument();
    expect(fetchCardsByDeck).toHaveBeenLastCalledWith("deck-1", 2);
    expect(screen.getByText("Page 2 of 2")).toBeInTheDocument();
  });

  test("creates a card with the new field names and links it to the deck", async () => {
    const user = userEvent.setup();
    const createdCard = { ...CARD, id: "card-2", front: "database" };
    fetchCardsByDeck
      .mockResolvedValueOnce({ count: 0, next: null, previous: null, results: [] })
      .mockResolvedValue({ count: 1, next: null, previous: null, results: [createdCard] });
    createCard.mockResolvedValue(createdCard);
    renderPage();

    await screen.findByRole("heading", { name: "Cards in Technical English" });
    await user.type(screen.getByLabelText("Front"), "database");
    await user.type(screen.getByLabelText("Back"), "a place to store data");
    await user.type(screen.getByLabelText("Front description"), "The database is available.");
    await user.type(screen.getByLabelText("Back description"), "The database is up and running.");
    await user.type(screen.getByLabelText("Tags"), "backend, data");
    await user.click(screen.getByRole("button", { name: "Add card" }));

    await waitFor(() => {
      expect(createCard).toHaveBeenCalledWith({
        front: "database",
        back: "a place to store data",
        front_description: "The database is available.",
        back_description: "The database is up and running.",
        tags: ["backend", "data"],
        deck_id: "deck-1",
      });
    });
    expect(await screen.findByRole("heading", { name: "database" })).toBeInTheDocument();
  });

  test("goes back a page after deleting the only card on the last page", async () => {
    const user = userEvent.setup();
    const lastCard = { ...CARD, id: "card-11", front: "database" };
    let deleted = false;
    fetchCardsByDeck.mockImplementation((_deckId, page = 1) => {
      if (page === 2 && !deleted) {
        return Promise.resolve({ count: 11, next: null, previous: "?page=1", results: [lastCard] });
      }
      return Promise.resolve({ count: deleted ? 10 : 11, next: deleted ? null : "?page=2", previous: null, results: [CARD] });
    });
    deleteCard.mockImplementation(() => {
      deleted = true;
      return Promise.resolve(null);
    });
    renderPage();

    await user.click(await screen.findByRole("button", { name: "Next" }));
    await user.click(await screen.findByRole("button", { name: "Delete card database" }));
    await user.click(within(screen.getByRole("dialog", { name: "Delete card" })).getByRole(
      "button",
      { name: "Confirm deletion" },
    ));

    expect(await screen.findByText("Page 1 of 1")).toBeInTheDocument();
    expect(fetchCardsByDeck).toHaveBeenLastCalledWith("deck-1", 1);
  });

  test("edits and deletes a card inline", async () => {
    const user = userEvent.setup();
    fetchCardsByDeck
      .mockResolvedValueOnce({ count: 1, next: null, previous: null, results: [CARD] })
      .mockResolvedValue({ count: 0, next: null, previous: null, results: [] });
    updateCard.mockResolvedValue({ ...CARD, back: "computer network" });
    deleteCard.mockResolvedValue(null);
    renderPage();

    await user.click(await screen.findByRole("button", { name: "Edit card network" }));
    const editForm = screen.getByRole("form", { name: "Edit card network" });
    const back = within(editForm).getByLabelText("Back");
    await user.clear(back);
    await user.type(back, "computer network");
    await user.click(within(editForm).getByRole("button", { name: "Save card" }));

    await waitFor(() => {
      expect(updateCard).toHaveBeenCalledWith(
        "card-1",
        expect.objectContaining({ back: "computer network" }),
      );
    });
    expect(await screen.findByText("computer network")).toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "Delete card network" }));
    const dialog = screen.getByRole("dialog", { name: "Delete card" });
    await user.click(within(dialog).getByRole("button", { name: "Confirm deletion" }));

    await waitFor(() => expect(deleteCard).toHaveBeenCalledWith("card-1"));
    expect(screen.queryByRole("heading", { name: "network" })).not.toBeInTheDocument();
    expect(screen.getByText("This deck has no cards yet.")).toBeInTheDocument();
  });
});
