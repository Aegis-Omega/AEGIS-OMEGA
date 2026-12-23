# AEGIS-Ω

An assistant you can call from a web page or an API, plus tools for recording what AI models did so that later changes to the record can be detected.

[![CI](https://img.shields.io/github/actions/workflow/status/Aegis-Omega/AEGIS-OMEGA/ci.yml?branch=main&label=CI)](https://github.com/Aegis-Omega/AEGIS-OMEGA/actions)
[![License](https://img.shields.io/badge/License-AGPL--3.0-blue)](LICENSE)

Built by Tarik Skalić in Bihać, Bosnia and Herzegovina. One-person project, no outside audit.

## What works today

| Part | State |
|------|-------|
| Agent API and web form (`worker-src/`) | Code is done and tested against a mocked model. It answers only once the server has a model key; [`/platform/status`](https://aegis-vertex.aegisomega.com/platform/status) shows whether it does. |
| Receipts for model calls (`packages/aegis-py/`) | Works offline. Records calls in a hash-chained file and checks it. |
| Reproducible-record demos (`genomics/`, `verifiable/`) | Work. Python, Node.js and Rust produce the same hash; CI checks this. |
| Creator tools (`platform-picker/`, `hook-generator/`, `content-calendar/`) | Run from source with your own DashScope key. |
| Governance library (`sovereign-omega-v2/`) and Rust crates (`aegis-cl-psi/`, `aegis-runtime/`) | Tested. Most of this code is not used by a running service. |

[`REPO_MAP.md`](REPO_MAP.md) lists which folders run in production, which are only tested and which are unused.

## Try it

No keys or installation, only Python 3 (the last command also needs Node.js and Rust):

```bash
git clone https://github.com/Aegis-Omega/AEGIS-OMEGA
cd AEGIS-OMEGA
python3 genomics/test_replay_proof.py       # same input gives the same hash; an edit is detected
python3 verifiable/test_generality.py       # the same method on a loan-decision example
bash verifiable/cross_language/verify.sh    # Python, Node.js and Rust agree on the hash
```

These show that a record can be reproduced and that edits to it are caught. They do not show that the recorded answer is right. The genomics and loan examples are small demonstrations, not medical or financial tools.

## Agent API

```bash
curl https://aegis-vertex.aegisomega.com/platform/agent \
  -H "x-api-key: YOUR_KEY" -H "Content-Type: application/json" \
  -d '{"task": "Compare the VAT rates in Croatia and Slovenia, with sources."}'
```

The model is Claude, by Anthropic. It can search the web, read pages and run code. The API accepts only the operator's key for now, so paid plans are closed. Reference: [aegisomega.com/docs](https://aegisomega.com/docs).

`POST /platform/collaborate` returns notes under 39 department headings. One model call writes all of them; they are not 39 agents.

## Work on the code

```bash
cd sovereign-omega-v2 && npm install
npm run test && npm run typecheck && npm run build
node scripts/verify-hashes.mjs              # three protected files are unchanged

cd ../aegis-cl-psi && cargo test            # do not use --all-features, it needs an AMD GPU toolkit
cd ../aegis-runtime && cargo test
cd ../hub && npm install && npm run build   # the website
```

Rules for contributors and coding agents are in [`AGENTS.md`](AGENTS.md) and [`CLAUDE.md`](CLAUDE.md).

`.claude.json` and `skill-hashes.sha256` are generated; do not edit them by hand. Their CI writer is `cognitive-manifest-refresh.yml`.

## Known limits

- Results computed on a GPU can differ between machines, so GPU code is outside the reproducibility checks.
- The peer-to-peer code has been tested but never run on a real network of machines.
- Checking a chain takes time proportional to its length, and old entries cannot be removed yet.

## License

AGPL-3.0-or-later. Copyright © 2025–2026 Tarik Skalić. The Python package in `packages/aegis-py/` is MIT.
