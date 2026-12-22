/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        navy: {
          950: '#060D18',
          900: '#08111E',
          850: '#0B1626',
          800: '#0D192B',
          750: '#102036',
          700: '#152842',
          600: '#1E3554',
          500: '#2A476E',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'Segoe UI', 'sans-serif'],
        mono: ['JetBrains Mono', 'Cascadia Code', 'Consolas', 'monospace'],
      },
      boxShadow: {
        glow: '0 0 0 1px rgba(56, 189, 248, 0.25), 0 8px 30px -12px rgba(14, 165, 233, 0.35)',
        card: '0 4px 20px -6px rgba(0, 0, 0, 0.45)',
      },
    },
  },
  plugins: [],
};
