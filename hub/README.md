# hub

The website at [aegisomega.com](https://aegisomega.com): home, tools, API docs, pricing and the GitHub Sponsors key page. React, TypeScript and Vite.

```bash
npm install
npm run dev
npm run build
npm run lint
```

`src/App.tsx` picks the page from the address. `src/components/Site.tsx` holds the shared navigation, footer and the live API status, which it reads from `/platform/status`.

The look comes from the AEGIS Ω design system in `src/design-system/`; read its README before changing any interface.
