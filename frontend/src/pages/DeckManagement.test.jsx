import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { createCategory, fetchCategories } from "../api/categories";
import { createDeck, fetchDecks } from "../api/decks";
import DeckListPage from "./DeckListPage";
import NewDeckPage from "./NewDeckPage";

vi.mock("../api/categories", () => ({
  createCategory: vi.fn(),
  fetchCategories: vi.fn(),
}));

vi.mock("../api/decks", () => ({
  createDeck: vi.fn(),
  fetchDecks: vi.fn(),
}));

function renderNewDeckPage() {
  return render(
    <MemoryRouter initialEntries={["/decks/new"]}>
      <Routes>
        <Route path="/decks/new" element={<NewDeckPage />} />
        <Route path="/decks/:deckId" element={<p>Detail created</p>} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("deck management", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchCategories.mockResolvedValue({ results: [] });
  });

  test("shows the empty state and a create link when there are no decks", async () => {
    fetchDecks.mockResolvedValue({ results: [] });

    render(
      <MemoryRouter>
        <DeckListPage />
      </MemoryRouter>,
    );

    expect(await screen.findByText("You have not created any decks yet.")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Create your first deck" })).toHaveAttribute("href", "/decks/new");
  });

  test("lists deck titles and descriptions with a link to the detail page", async () => {
    fetchDecks.mockResolvedValue({
      results: [{ id: "deck-1", title: "Technical English", description: "Backend vocabulary" }],
    });

    render(
      <MemoryRouter>
        <DeckListPage />
      </MemoryRouter>,
    );

    expect(await screen.findByRole("heading", { name: "Technical English" })).toBeInTheDocument();
    expect(screen.getByText("Backend vocabulary")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Open deck Technical English" })).toHaveAttribute(
      "href",
      "/decks/deck-1",
    );
    expect(screen.getByRole("link", { name: "Study deck Technical English" })).toHaveAttribute(
      "href",
      "/decks/deck-1/study",
    );
  });

  test("creates a valid deck and navigates to the detail page", async () => {
    const user = userEvent.setup();
    fetchCategories.mockResolvedValue({ results: [{ id: "cat-1", name: "Languages" }] });
    createDeck.mockResolvedValue({ id: "deck-new", title: "English" });
    renderNewDeckPage();

    await user.type(screen.getByLabelText("Title"), "English");
    await user.type(screen.getByLabelText("Description"), "Daily vocabulary");
    await user.selectOptions(await screen.findByLabelText("Category"), "cat-1");
    await user.type(screen.getByLabelText("Daily review goal"), "20");
    await user.click(screen.getByRole("button", { name: "Create deck" }));

    await waitFor(() => {
      expect(createDeck).toHaveBeenCalledWith({
        title: "English",
        description: "Daily vocabulary",
        category_id: "cat-1",
        daily_review_goal: 20,
      });
    });
    expect(await screen.findByText("Detail created")).toBeInTheDocument();
  });

  test("creates a category inline and selects it before creating the deck", async () => {
    const user = userEvent.setup();
    createCategory.mockResolvedValue({ id: "cat-2", name: "Programming" });
    createDeck.mockResolvedValue({ id: "deck-2", title: "Python" });
    renderNewDeckPage();

    await user.type(screen.getByLabelText("Title"), "Python");
    await user.selectOptions(await screen.findByLabelText("Category"), "__new__");
    expect(screen.getByRole("button", { name: "Create deck" })).toBeDisabled();
    await user.type(screen.getByLabelText("New category name"), "Programming");
    await user.click(screen.getByRole("button", { name: "Create category" }));

    await waitFor(() => expect(createCategory).toHaveBeenCalledWith({ name: "Programming" }));
    expect(screen.getByLabelText("Category")).toHaveValue("cat-2");
    expect(screen.getByRole("button", { name: "Create deck" })).toBeEnabled();

    await user.click(screen.getByRole("button", { name: "Create deck" }));

    await waitFor(() => {
      expect(createDeck).toHaveBeenCalledWith(
        expect.objectContaining({ category_id: "cat-2" }),
      );
    });
  });
});
