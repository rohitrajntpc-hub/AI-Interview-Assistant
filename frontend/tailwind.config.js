export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: { navy: '#12123A', violet: '#5B3FE0', lilac: '#7C5CFF', lavender: '#EEEBFB',
        ringGreen: '#248660', ringBlue: '#3569CC', ringOrange: '#A85B20', ringPurple: '#7149DA' },
      borderRadius: { card: '20px' },
      boxShadow: { card: '0 10px 30px rgba(37, 26, 83, 0.07)' },
    },
  },
}
