/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ['"Plus Jakarta Sans"', "Inter", "-apple-system", "BlinkMacSystemFont", "Segoe UI", "sans-serif"],
        editorial: ['"Instrument Serif"', "Georgia", '"Times New Roman"', "serif"],
        mono: ['"JetBrains Mono"', "ui-monospace", "SFMono-Regular", "Menlo", "monospace"],
      },
      colors: {
        obsidian: {
          950: "#06080d",
          900: "#0a0e17",
          850: "#0e1422",
          800: "#131b2e",
        },
      },
    },
  },
  plugins: [],
};
