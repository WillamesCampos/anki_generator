// Design tokens (colors, typography, spacing) — see AUDIT.md for the
// rationale behind each value. Do not edit a value without updating the
// audit.

export const colors = {
  accent: "rgb(255, 152, 0)",
  textPrimary: "rgb(0, 0, 0)",
  textSecondary: "rgba(0, 0, 0, 0.5)",
  textOnDark: "rgba(255, 255, 255, 0.9)",
  border: "rgba(0, 0, 0, 0.1)",
  bgLight: "rgb(242, 242, 242)",
  bgDark: "rgb(0, 0, 0)",
  white: "rgb(255, 255, 255)",
  overlay: "rgba(0, 0, 0, 0.5)",
  ratingAgain: "rgb(220, 38, 38)",
  ratingHard: "rgb(245, 158, 11)",
  ratingGood: "rgb(37, 99, 235)",
  ratingEasy: "rgb(21, 128, 61)",
};

export const typography = {
  fontFamily: '"Outfit", sans-serif',
  fontSizeBase: "16px",
  lineHeightBase: "150%",
  // Headline scale adapted from the reference (86px -> 34px), scaled down
  // proportionally for a dashboard context — see AUDIT.md.
  fontSizeXl: "32px",
  fontSizeLg: "22px",
  fontSizeMd: "18px",
  fontSizeSm: "14px",
  fontSizeUpper: "12px",
  letterSpacingUpper: "2px",
};

export const spacing = {
  xs: "10px",
  sm: "15px",
  md: "30px",
  lg: "50px",
  xl: "60px",
};

export const radius = {
  pill: "70px",
  card: "16px", // adapted from 40px — see the note in AUDIT.md
  circle: "50%",
};
