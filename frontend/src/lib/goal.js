// Study goal — a local preference (cards reviewed per day) stored in
// localStorage. The per-deck `daily_review_goal` is persisted by the backend;
// this is the global fallback used by the home page.

const GOAL_KEY = "anki_generator_daily_goal";
const DEFAULT_GOAL = 20;

export function getDailyGoal() {
  const stored = localStorage.getItem(GOAL_KEY);
  return stored ? Number(stored) : DEFAULT_GOAL;
}

export function setDailyGoal(value) {
  localStorage.setItem(GOAL_KEY, String(value));
}

export function computeGoalProgress(reviews, goal) {
  const today = new Date().toDateString();
  const reviewedToday = reviews.filter((review) => new Date(review.reviewed_at).toDateString() === today).length;

  return {
    reviewedToday,
    goal,
    percentage: goal > 0 ? Math.min(100, Math.round((reviewedToday / goal) * 100)) : 0,
  };
}
