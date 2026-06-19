/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  darkMode: 'class',
  theme: {
    extend: {
      colors: {
        primary: '#2563EB',    // Medical Blue
        secondary: '#64748b',  // Slate 500
        success: '#10B981',    // Emerald
        accent: '#2563EB',     // Blue
        warning: '#F59E0B',    // Amber
        danger: '#EF4444',     // Red
        background: '#F8FAFC', // Slate 50
        card: '#FFFFFF',       // Pure White
      },
      fontFamily: {
        sans: ['Inter', 'Plus Jakarta Sans', 'sans-serif'],
      }
    },
  },
  plugins: [],
}
