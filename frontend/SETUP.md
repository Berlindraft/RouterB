# React setup

Run these commands from the parent directory. Node.js 22.12 or newer and npm are required.

```bash
npx create-vite@latest react --template react
cd react
npm install
npm install -D tailwindcss @tailwindcss/vite
```

Import the Tailwind Vite plugin in `vite.config.js` and add it after the React plugin:

```js
import react from '@vitejs/plugin-react'
import tailwindcss from '@tailwindcss/vite'
import { defineConfig } from 'vite'

export default defineConfig({
  plugins: [react(), tailwindcss()],
})
```

Replace `src/index.css` with:

```css
@import "tailwindcss";
```

Replace `src/App.jsx` with:

```jsx
function App() {
  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-950 p-6">
      <h1 className="text-4xl font-bold tracking-tight text-white">hello zyron</h1>
    </main>
  )
}

export default App
```

Remove the unused starter assets and `src/App.css`, then verify with `npm run build`.
