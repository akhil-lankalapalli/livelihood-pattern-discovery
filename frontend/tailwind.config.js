/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      fontFamily: { sans: ["Inter", "system-ui", "sans-serif"], mono: ["'IBM Plex Mono'", "ui-monospace", "monospace"] },
      colors: {
        ink: { DEFAULT: "#14213D", 2: "#33415C", 3: "#5C677D" },
        line: "#E3E7EE", canvas: "#F6F7F9",
        accent: { DEFAULT: "#0F766E", soft: "#E6F2F1", deep: "#0B5751" },
        warn: { DEFAULT: "#B45309", soft: "#FEF3E2" },
      },
      boxShadow: { card: "0 1px 2px rgba(20,33,61,.04), 0 1px 1px rgba(20,33,61,.03)" },
    },
  },
  plugins: [],
};
