/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#132337",
        navy: "#0B1F33",
        mist: "#E7EDF2",
        line: "#D5DEE6",
        teal: "#0F766E",
      },
      fontFamily: {
        sans: ["Source Sans 3", "ui-sans-serif", "sans-serif"],
        serif: ["Source Serif 4", "ui-serif", "serif"],
      },
    },
  },
  plugins: [],
};
