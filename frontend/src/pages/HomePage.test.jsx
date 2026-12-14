import { render, screen, waitFor } from "@testing-library/react";
import { forwardRef } from "react";
import { MemoryRouter } from "react-router-dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import { fetchDeck, fetchDeckStatistics } from "../api/decks";
import { fetchReviews } from "../api/reviews";
import { colors, radius } from "../tokens/tokens";
import HomePage from "./HomePage";

vi.mock("../api/decks", () => ({
  fetchDeck: vi.fn(),
  fetchDeckStatistics: vi.fn(),
}));

vi.mock("../api/reviews", () => ({
  fetchReviews: vi.fn(),
}));

vi.mock("react-chartjs-2", () => ({
  Bar: forwardRef(function Bar({ data, options, ...chartProps }, ref) {
    return (
    <div
      {...chartProps}
      ref={ref}
      role="img"
      data-values={data.datasets[0].data.join(",")}
      data-border-color={data.datasets[0].borderColor}
      data-hover-background={data.datasets[0].hoverBackgroundColor}
      data-border-radius={data.datasets[0].borderRadius}
      data-x-grid={String(options.scales.x.grid.display)}
      data-y-begin-at-zero={String(options.scales.y.beginAtZero)}
      data-tooltip-background={options.plugins.tooltip.backgroundColor}
      data-animation={options.animation === false ? "disabled" : "default"}
    />
    );
  }),
}));

const LAST_DECK = {
  id: "deck-last",
  title: "Hospedagem e Transporte",
  description: "Travel vocabulary",
};

function renderHome() {
  return render(
    <MemoryRouter>
      <HomePage />
    </MemoryRouter>,
  );
}

describe("home statistics", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  beforeEach(() => {
    vi.clearAllMocks();
    fetchReviews.mockResolvedValue({
      results: [
        { id: "review-1", deck_id: "deck-last", rating: "again", reviewed_at: "2026-08-31T12:00:00Z" },
        { id: "review-2", deck_id: "deck-other", rating: "easy", reviewed_at: "2026-08-31T11:00:00Z" },
      ],
    });
    fetchDeck.mockResolvedValue(LAST_DECK);
    fetchDeckStatistics.mockResolvedValue({
      rating_distribution: { again: 3, hard: 4, good: 3, easy: 2 },
    });
  });

  test("uses the last deck's full history instead of adding up other decks' reviews", async () => {
    renderHome();

    expect(await screen.findByText("Hospedagem e Transporte")).toBeInTheDocument();
    const chart = await screen.findByRole("img", {
      name: "Home rating distribution",
    });

    expect(fetchDeckStatistics).toHaveBeenCalledWith("deck-last");
    expect(chart).toHaveAttribute("data-values", "3,4,3,2");
    expect(chart).toHaveAttribute("aria-describedby", "home-rating-summary");
    expect(chart).toHaveAttribute("data-border-color", colors.textPrimary);
    expect(chart).toHaveAttribute("data-hover-background", colors.bgDark);
    expect(chart).toHaveAttribute("data-border-radius", String(Number.parseFloat(radius.card)));
    expect(chart).toHaveAttribute("data-x-grid", "false");
    expect(chart).toHaveAttribute("data-y-begin-at-zero", "true");
    expect(chart).toHaveAttribute("data-tooltip-background", colors.bgDark);

    const summary = screen.getByRole("list", { name: "Rating summary" });
    expect(summary).toHaveAttribute("id", "home-rating-summary");
    expect(summary).toHaveTextContent("Again3");
    expect(summary).toHaveTextContent("Hard4");
    expect(summary).toHaveTextContent("Good3");
    expect(summary).toHaveTextContent("Easy2");
  });

  test("disables chart animation when the user prefers reduced motion", async () => {
    vi.stubGlobal("matchMedia", vi.fn().mockReturnValue({ matches: true }));

    renderHome();

    const chart = await screen.findByRole("img", {
      name: "Home rating distribution",
    });
    expect(chart).toHaveAttribute("data-animation", "disabled");
  });

  test("keeps the last-deck card when the statistics request fails", async () => {
    fetchDeckStatistics.mockRejectedValue(new Error("offline"));

    renderHome();

    expect(await screen.findByText("Hospedagem e Transporte")).toBeInTheDocument();
    expect(await screen.findByRole("alert")).toHaveTextContent(
      "Could not load statistics for the last deck.",
    );
  });

  test("does not request deck statistics when there are no reviews yet", async () => {
    fetchReviews.mockResolvedValue({ results: [] });

    renderHome();

    expect(await screen.findByText("You have not reviewed any cards yet.")).toBeInTheDocument();
    await waitFor(() => expect(fetchDeckStatistics).not.toHaveBeenCalled());
  });
});

describe("paths to the study screen", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  test("with a valid last deck: 'Continue studying' points to the deck and the CTA invites switching decks", async () => {
    fetchReviews.mockResolvedValue({
      results: [
        { id: "review-1", deck_id: "deck-last", rating: "again", reviewed_at: "2026-08-31T12:00:00Z" },
      ],
    });
    fetchDeck.mockResolvedValue(LAST_DECK);
    fetchDeckStatistics.mockResolvedValue({ rating_distribution: {} });

    renderHome();

    await screen.findByText("Hospedagem e Transporte");

    const continueLink = screen.getByRole("link", { name: "Continue studying" });
    expect(continueLink).toHaveAttribute(
      "href",
      "/decks/deck-last/study",
    );
    expect(continueLink).toHaveClass("ui-button", "ui-button--primary");
    expect(continueLink).toHaveAttribute("data-home-action", "continue");

    const ctaCopy = screen.getByText("Not the deck you want to study now? Pick your deck!");
    expect(ctaCopy).toBeInTheDocument();
    expect(ctaCopy).toHaveClass("home-page__study-cta-copy");
    const decksLink = screen.getByRole("link", { name: "View my decks" });
    expect(decksLink).toHaveAttribute("href", "/decks");
    expect(decksLink).toHaveClass("ui-button", "ui-button--secondary");
    expect(decksLink).toHaveAttribute("data-home-action", "decks");
    const eyeIcon = decksLink.querySelector(".home-page__decks-eye-icon");
    expect(eyeIcon).toHaveAttribute("aria-hidden", "true");
    expect(eyeIcon).toHaveAttribute("focusable", "false");
  });

  test("with no reviews: no 'Continue studying' button, CTA invites picking a deck", async () => {
    fetchReviews.mockResolvedValue({ results: [] });

    renderHome();

    await screen.findByText("You have not reviewed any cards yet.");

    expect(screen.queryByRole("link", { name: "Continue studying" })).not.toBeInTheDocument();
    expect(screen.getByText("Pick a deck to start studying!")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "View my decks" })).toHaveAttribute("href", "/decks");
  });

  test("most recent review's deck is no longer accessible: no 'Continue studying' button, neutral CTA", async () => {
    fetchReviews.mockResolvedValue({
      results: [
        { id: "review-1", deck_id: "deck-deleted", rating: "again", reviewed_at: "2026-08-31T12:00:00Z" },
      ],
    });
    fetchDeck.mockRejectedValue({ status: 404, message: "Not found" });

    renderHome();

    await waitFor(() => expect(fetchDeck).toHaveBeenCalledWith("deck-deleted"));
    await waitFor(() =>
      expect(screen.queryByRole("link", { name: "Continue studying" })).not.toBeInTheDocument(),
    );
    expect(screen.getByText("Pick a deck to start studying!")).toBeInTheDocument();
  });
});

describe("home study goal", () => {
  beforeEach(() => {
    vi.clearAllMocks();
    fetchReviews.mockResolvedValue({ results: [] });
  });

  test("shows the initial goal as accessible progress", async () => {
    renderHome();
    await screen.findByText("You have not reviewed any cards yet.");

    const progress = screen.getByRole("progressbar", { name: "Daily goal progress" });
    expect(progress).toHaveAttribute("aria-valuemin", "0");
    expect(progress).toHaveAttribute("aria-valuemax", "100");
    expect(progress).toHaveAttribute("aria-valuenow", "0");
    expect(progress).toHaveAttribute("aria-valuetext", "0 of 20 cards reviewed today");
    expect(screen.getByText("20 cards left to reach your goal")).toBeInTheDocument();
    expect(screen.getByText("0%", { selector: ".home-page__goal-percent" })).toBeInTheDocument();
  });

  test("computes partial progress from today's reviews", async () => {
    const today = new Date().toISOString();
    fetchReviews.mockResolvedValue({
      results: Array.from({ length: 5 }, (_, index) => ({
        id: `review-${index}`,
        deck_id: "deck-last",
        rating: "good",
        reviewed_at: today,
      })),
    });
    fetchDeck.mockResolvedValue(LAST_DECK);
    fetchDeckStatistics.mockResolvedValue({ rating_distribution: {} });

    renderHome();

    const progress = screen.getByRole("progressbar", { name: "Daily goal progress" });
    await waitFor(() => expect(progress).toHaveAttribute("aria-valuenow", "25"));
    expect(progress).toHaveAttribute("aria-valuetext", "5 of 20 cards reviewed today");
    expect(screen.getByText("15 cards left to reach your goal")).toBeInTheDocument();
  });

  test("shows completion when the daily goal is reached", async () => {
    const today = new Date().toISOString();
    fetchReviews.mockResolvedValue({
      results: Array.from({ length: 20 }, (_, index) => ({
        id: `review-${index}`,
        deck_id: "deck-last",
        rating: "easy",
        reviewed_at: today,
      })),
    });
    fetchDeck.mockResolvedValue(LAST_DECK);
    fetchDeckStatistics.mockResolvedValue({ rating_distribution: {} });

    renderHome();

    const progress = screen.getByRole("progressbar", { name: "Daily goal progress" });
    await waitFor(() => expect(progress).toHaveAttribute("aria-valuenow", "100"));
    expect(screen.getByText("Goal reached today!")).toBeInTheDocument();
  });

});
