import { svg } from "lit";

// Drawn on 24 by 24, like Home Assistant's own icons.
const cart =
  "M6 7.25L8.2 7.25A0.75 0.75 0 0 1 8.2 8.75L6 8.75A0.75 0.75 0 0 1 6 7.25Z" +
  "M8.92 7.81L11.42 17.21A0.75 0.75 0 0 1 9.98 17.59L7.48 8.19A0.75 0.75 0 0 1 8.92 7.81Z" +
  "M10.7 16.65L19.4 16.65A0.75 0.75 0 0 1 19.4 18.15L10.7 18.15A0.75 0.75 0 0 1 10.7 16.65Z" +
  "M8.9 9.65L21.4 9.65A0.75 0.75 0 0 1 21.4 11.15L8.9 11.15A0.75 0.75 0 0 1 8.9 9.65Z" +
  "M22.12 10.6L20.92 15A0.75 0.75 0 0 1 19.48 14.6L20.68 10.2A0.75 0.75 0 0 1 22.12 10.6Z" +
  "M20.2 15.55L10 15.55A0.75 0.75 0 0 1 10 14.05L20.2 14.05A0.75 0.75 0 0 1 20.2 15.55Z" +
  "M10.3 20.4A1.3 1.3 0 0 1 12.9 20.4A1.3 1.3 0 0 1 10.3 20.4Z" +
  "M17.1 20.4A1.3 1.3 0 0 1 19.7 20.4A1.3 1.3 0 0 1 17.1 20.4Z";
const sparkles =
  "M19.6 2L20.35 4.65L23 5.4L20.35 6.15L19.6 8.8L18.85 6.15L16.2 5.4L18.85 4.65Z" +
  "M15.4 2L15.75 3.25L17 3.6L15.75 3.95L15.4 5.2L15.05 3.95L13.8 3.6L15.05 3.25Z";
const speed =
  "M2.6 11L5.6 11A0.6 0.6 0 0 1 5.6 12.2L2.6 12.2A0.6 0.6 0 0 1 2.6 11Z" +
  "M1.6 13.6L6.2 13.6A0.6 0.6 0 0 1 6.2 14.8L1.6 14.8A0.6 0.6 0 0 1 1.6 13.6Z" +
  "M2.8 16.2L6.8 16.2A0.6 0.6 0 0 1 6.8 17.4L2.8 17.4A0.6 0.6 0 0 1 2.8 16.2Z";

/** The logo in one colour, for Home Assistant's icon component, which gives it that. */
export const logo = cart + sparkles + speed;

/** The logo as in the integration's icon, in its own colours, which work on any theme. */
export const logoInColour = svg`
  <defs>
    <linearGradient id="logo-background" x1="0" y1="0" x2="0" y2="1">
      <stop stop-color="#5c6bc0"></stop>
      <stop offset="1" stop-color="#283593"></stop>
    </linearGradient>
  </defs>
  <rect width="24" height="24" rx="5.5" fill="url(#logo-background)"></rect>
  <g transform="translate(2.6 2.4) scale(.79)" fill="#fff">
    <path d=${cart}></path>
    <path d=${speed} opacity=".85"></path>
    <path d=${sparkles} fill="#ffd54f"></path>
  </g>
`;
