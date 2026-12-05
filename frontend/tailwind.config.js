/** @type {import('tailwindcss').Config} */
const v = (name) => `rgb(var(--${name}) / <alpha-value>)`

export default {
  darkMode: 'class',
  content: ['./index.html', './src/**/*.{js,jsx}'],
  theme: {
    extend: {
      colors: {
        // Brand blue. The values live in index.css so one class name works in both themes.
        brand: Object.fromEntries([50, 100, 200, 300, 400, 500, 600, 700, 800, 900, 950].map((n) => [n, v(`brand-${n}`)])),
        link: v('link'),
        navy: '#0b2f4f',
        // Cool grays instead of Tailwind's default slate
        slate: {
          50: '#f7f9fb', 100: '#eef2f6', 200: '#dfe5ec', 300: '#c8d1db', 400: '#9aa6b4',
          500: '#6b7787', 600: '#525d6b', 700: '#3c4652', 800: '#252c35', 900: '#1a1f26', 950: '#12161b',
        },
      },
      fontFamily: {
        sans: ['"Segoe UI"', 'system-ui', '-apple-system', 'BlinkMacSystemFont', 'Roboto', '"Helvetica Neue"', 'Arial', 'sans-serif'],
      },
      borderRadius: { md: '3px', lg: '4px', xl: '6px' },
    },
  },
  plugins: [],
}
