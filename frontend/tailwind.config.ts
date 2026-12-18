import type { Config } from "tailwindcss";
import animate from "tailwindcss-animate";

const token = (name: string) => `hsl(var(--${name}) / <alpha-value>)`;

export default {
  darkMode: "class",
  content: ["./app/**/*.tsx", "./components/**/*.tsx"],
  theme: {
    extend: {
      colors: {
        background: token("background"), foreground: token("foreground"), card: token("card"),
        muted: token("muted"), "muted-foreground": token("muted-foreground"),
        border: token("border"), primary: token("primary"),
        "primary-foreground": token("primary-foreground"), accent: token("accent"),
        destructive: token("destructive"),
      },
      fontFamily: { sans: ["'Plus Jakarta Sans Variable'", "system-ui", "sans-serif"] },
    },
  },
  plugins: [animate],
} satisfies Config;
