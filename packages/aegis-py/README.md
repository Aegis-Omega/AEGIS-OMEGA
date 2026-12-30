# aegis-omega

A Python library and an `aegis` command that:

- record calls to AI models in a hash-chained file, so later changes to the file can be detected;
- compare a model's claims with the evidence you gave it, field by field;
- talk to an AEGIS Python server.

The first two work offline or with your own Anthropic key. Python 3.10 or newer, no required dependencies.

## Install

```bash
pip install "git+https://github.com/Aegis-Omega/AEGIS-OMEGA.git#subdirectory=packages/aegis-py"
```

## Record model calls

```python
from anthropic import Anthropic
from aegis.receipts import Recorder, wrap_anthropic

client = wrap_anthropic(Anthropic(), Recorder("receipts.json"))
client.messages.create(model="claude-opus-5-5", max_tokens=256,
                       messages=[{"role": "user", "content": "hi"}])
```

```bash
aegis verify-receipts receipts.json   # VALID / INVALID, exit code 0 / 1
```

Every call appends a hash-chained envelope (request and response digests, model,
provider, sequence, previous hash). Editing, reordering or dropping any receipt
makes verification fail. A VALID chain proves integrity and order only: it does
not yet prove who recorded it (signing is Phase 2).

## Check claims against evidence

A valid receipt chain proves what the model said, not that it was right.
`verified_answer` makes the model return its answer **plus one structured claim per
evidence record it relies on** (JSON-schema enforced), compares every claim with
the evidence field by field (no model as judge), and writes the verdict into the
receipt:

```python
from aegis.evidence import verified_answer
result = verified_answer(Anthropic(), Recorder("receipts.json"),
                         question="Summarise these variants.",
                         evidence=[{"position": 5, "reference": "C", "alternate": "T",
                                    "read_support": 2, "classification": "uncertain_significance"}],
                         key="position")
result["verdict"]   # {"status": "claims_consistent_prose_unchecked" | "contradicted" | "unverified_no_claims" | "unverified_incomplete_claims" | "refused", "findings": [...]}
```

A claim about a record that does not exist is `fabricated`; a differing field is a
`mismatch`. Scope: structured claims against structured evidence only.

## Talking to a server

The server commands (`status`, `collaborate`, `execute`, `get`, `delete`) and the `AegisClient` and `AsyncAegisClient` classes expect the response format of the Python server in `sovereign-omega-v2/python/`. Run that server and point the command at it:

```bash
aegis --base http://localhost:7890 --key YOUR_KEY status
aegis --base http://localhost:7890 --key YOUR_KEY collaborate "Enter the EU fintech market" --mode gtm
```

They do not work with the public API at `aegis-vertex.aegisomega.com`, which returns different fields. Call that one over HTTP; see the [API docs](https://aegisomega.com/docs).

`collaborate` returns notes under 39 department headings. With `--live` one model call writes all of them; without it the text comes from templates.

| Setting | Purpose |
|---------|---------|
| `AEGIS_API_KEY` or `--key` | Key for the server |
| `AEGIS_BASE_URL` or `--base` | Server address |

## License

MIT
