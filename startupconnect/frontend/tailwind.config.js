/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 50: "#eef3f8", 100: "#d5e1ee", 200: "#a9c0d9", 600: "#1e3a5f", 700: "#17304f", 800: "#112640", 900: "#0c1d33" },
        teal: { 50: "#e6f7f5", 100: "#c4ece7", 300: "#5fd0c3", 400: "#2fb9aa", 500: "#14a394", 600: "#0f8579", 700: "#0d6b62" },
        amberx: { 50: "#fdf3e6", 100: "#fbe4c4", 700: "#a35a07" },
      },
      fontFamily: { sans: ["Inter", "Segoe UI", "system-ui", "sans-serif"], display: ["Space Grotesk", "Inter", "sans-serif"] },
    },
  },
  plugins: [],
};
