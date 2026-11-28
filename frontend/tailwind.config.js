/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#172B3A",
        navy: "#0B1F33",
        mist: "#F1F5F9",
        line: "#DCE4ED",
        teal: "#0F766E",
        canvas: "#F4F7FB",
        muted: "#64748B",
        info: "#1D4ED8",
      },
      fontFamily: {
        sans: ["Inter", "ui-sans-serif", "system-ui", "Segoe UI", "sans-serif"],
        serif: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"],
      },
      boxShadow: {
        card: "0 1px 2px rgba(15, 23, 42, 0.06)",
      },
      transitionDuration: {
        ui: "160ms",
      },
    },
  },
  plugins: [],
};
