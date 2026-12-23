# hub

The website at [aegisomega.com](https://aegisomega.com): home, API docs, pricing and the GitHub Sponsors key page. React, TypeScript and Vite.

```bash
npm install
npm run dev
npm run build
npm run lint
```

`src/App.tsx` picks the page from the address. `src/components/Site.tsx` holds the shared navigation, footer and the live API status, which it reads from `/platform/status`.

The home page is one scene. `src/scene/checks.ts` holds the checks that run in the visitor's browser, `una.js` draws the river and the fish, and `HomePage.tsx` connects them. Add `?lang=bs` or `?lang=en` to choose the language.

The look of the other pages comes from the AEGIS Ω design system in `src/design-system/`; read its README before changing any interface.
