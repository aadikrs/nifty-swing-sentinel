/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        ink: "#14213D",
        paper: "#EEF1F4",
        card: "#FBFCFD",
        rule: "#CBD2DB",
        mute: "#5B6678",
        gain: "#0F766E",
        loss: "#B42318",
        amber: { DEFAULT: "#E09F1F", deep: "#8A5A00", soft: "#FBEFD0" },
      },
      fontFamily: {
        sans: ["ui-sans-serif", "system-ui", "-apple-system", "Segoe UI", "Roboto", "Noto Sans", "sans-serif"],
        serif: ["Iowan Old Style", "Palatino Linotype", "Georgia", "ui-serif", "serif"],
      },
    },
  },
  plugins: [],
};
