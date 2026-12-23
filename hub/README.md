# hub

The website at [aegisomega.com](https://aegisomega.com): home, tools, API docs, pricing and the GitHub Sponsors key page. React, TypeScript and Vite.

```bash
npm install
npm run dev
npm run build
npm run lint
```

`src/App.tsx` picks the page from the address. `src/components/Site.tsx` holds the shared navigation, footer and the live API status, which it reads from `/platform/status`.

`src/components/console/ConsolePage.tsx` is not linked from any page; it shows simulated data when the API is off.
