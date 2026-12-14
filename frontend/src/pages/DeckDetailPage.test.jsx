import { render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, test, vi } from "vitest";

import { fetchCardCount } from "../api/cards";
import { fetchCategories } from "../api/categories";
import { deleteDeck, fetchDeck, fetchDeckStatistics, fetchDecks, updateDeck } from "../api/decks";
import { colors } from "../tokens/tokens";
import DeckDetailPage from "./DeckDetailPage";
import DeckListPage from "./DeckListPage";

vi.mock("../api/cards", () => ({
  fetchCardCount: vi.fn(),
}));

vi.mock("../api/categories", () => ({
  createCategory: vi.fn(),
  fetchCategories: vi.fn(),
}));

vi.mock("../api/decks", () => ({
  deleteDeck: vi.fn(),
  fetchDeck: vi.fn(),
  fetchDeckStatistics: vi.fn(),
  fetchDecks: vi.fn(),
  updateDeck: vi.fn(),
}));

vi.mock("react-chartjs-2", () => ({
  Bar: ({ data, options, ...chartProps }) => (
    <div
      {...chartProps}
      role="img"
      data-values={data.datasets[0].data.join(",")}
      data-border-color={data.datasets[0].borderColor}
      data-hover-background={data.datasets[0].hoverBackgroundColor}
      data-x-grid={String(options.scales.x.grid.display)}
      data-y-begin-at-zero={String(options.scales.y.beginAtZero)}
      data-tooltip-background={options.plugins.tooltip.backgroundColor}
    />
  ),
}));

const DECK = {
  id: "deck-1",
  title: "Technical English",
  description: "Backend vocabulary",
  category_id: null,
  daily_review_goal: 15,
};

function renderDetail() {
  return render(
    <MemoryRouter initialEntries={["/decks/deck-1"]}>
      <Routes>
        <Route path="/decks/:deckId" element={<DeckDetailPage />} />
        <Route path="/decks" element={<DeckListPage />} />
      </Routes>
    </MemoryRouter>,
  );
}

describe("deck detail", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchDeck.mockResolvedValue(DECK);
    fetchDecks.mockResolvedValue({ results: [] });
    fetchCardCount.mockResolvedValue({ count: 0 });
    fetchDeckStatistics.mockResolvedValue({
      rating_distribution: { again: 0, hard: 0, good: 0, easy: 0 },
      reviewed_today: 0,
      daily_review_goal: 15,
      goal_progress_percentage: 0,
    });
    fetchCategories.mockResolvedValue({ results: [] });
  });

  test("shows the deck data and only the card count on the detail page", async () => {
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Technical English" })).toBeInTheDocument();
    expect(screen.getByText("Backend vocabulary")).toBeInTheDocument();
    expect(await screen.findByText("0 cards")).toBeInTheDocument();
    expect(fetchCardCount).toHaveBeenCalledWith("deck-1");
    expect(screen.queryByRole("form", { name: "Add card" })).not.toBeInTheDocument();
  });

  test("uses the singular form and links to all cards", async () => {
    fetchCardCount.mockResolvedValue({ count: 1 });
    renderDetail();

    expect(await screen.findByText("1 card")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View all cards" })).toHaveAttribute(
      "href",
      "/decks/deck-1/cards",
    );
  });

  test("shows its own error when the count fails", async () => {
    fetchCardCount.mockRejectedValue(new Error("offline"));
    renderDetail();

    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not load the card count.",
    );
  });

  test("shows the deck's historical distribution across the four ratings", async () => {
    fetchDeckStatistics.mockResolvedValue({
      rating_distribution: { again: 2, hard: 3, good: 5, easy: 7 },
      reviewed_today: 1,
      daily_review_goal: 15,
      goal_progress_percentage: 7,
    });
    renderDetail();

    const chart = await screen.findByRole("img", { name: "Deck rating distribution" });
    expect(chart).toHaveAttribute("data-values", "2,3,5,7");
    expect(chart).toHaveAttribute("aria-describedby", "deck-rating-summary");
    expect(chart).toHaveAttribute("data-border-color", colors.textPrimary);
    expect(chart).toHaveAttribute("data-hover-background", colors.bgDark);
    expect(chart).toHaveAttribute("data-x-grid", "false");
    expect(chart).toHaveAttribute("data-y-begin-at-zero", "true");
    expect(chart).toHaveAttribute("data-tooltip-background", colors.bgDark);

    const summary = screen.getByRole("list", { name: "Rating summary" });
    expect(summary).toHaveAttribute("id", "deck-rating-summary");
    expect(summary).toHaveTextContent("Again2");
    expect(summary).toHaveTextContent("Hard3");
    expect(summary).toHaveTextContent("Good5");
    expect(summary).toHaveTextContent("Easy7");
    expect(fetchDeckStatistics).toHaveBeenCalledWith("deck-1");
  });

  test("keeps the detail page usable when statistics fail", async () => {
    fetchDeckStatistics.mockRejectedValue(new Error("offline"));
    renderDetail();

    expect(await screen.findByRole("heading", { name: "Technical English" })).toBeInTheDocument();
    expect(await screen.findByText("Could not load the deck statistics.")).toHaveAttribute(
      "role",
      "alert",
    );
    expect(screen.getByRole("link", { name: "View all cards" })).toBeInTheDocument();
  });

  test("edits the deck inline and reflects the persisted data", async () => {
    const user = userEvent.setup();
    updateDeck.mockResolvedValue({ ...DECK, title: "English for APIs", daily_review_goal: 25 });
    renderDetail();

    await user.click(await screen.findByRole("button", { name: "Edit deck" }));
    const title = screen.getByLabelText("Title");
    await user.clear(title);
    await user.type(title, "English for APIs");
    const goal = screen.getByLabelText("Daily review goal");
    await user.clear(goal);
    await user.type(goal, "25");
    await user.click(screen.getByRole("button", { name: "Save changes" }));

    await waitFor(() => {
      expect(updateDeck).toHaveBeenCalledWith(
        "deck-1",
        expect.objectContaining({ title: "English for APIs", daily_review_goal: 25 }),
      );
    });
    expect(await screen.findByRole("heading", { name: "English for APIs" })).toBeInTheDocument();
  });

  test("confirms deck deletion, warns about retention and returns to the list", async () => {
    const user = userEvent.setup();
    deleteDeck.mockResolvedValue(null);
    renderDetail();

    await user.click(await screen.findByRole("button", { name: "Delete deck" }));
    const dialog = screen.getByRole("dialog", { name: "Delete deck" });
    expect(dialog).toHaveTextContent("7 days");
    await user.click(within(dialog).getByRole("button", { name: "Confirm deletion" }));

    await waitFor(() => expect(deleteDeck).toHaveBeenCalledWith("deck-1"));
    expect(await screen.findByText("You have not created any decks yet.")).toBeInTheDocument();
  });

});
