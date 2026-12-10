# December Spec: Progress and Handoff

Where the work on `docs/specs/2026-12-feature-spec.md` stands. Read this first when picking
the work back up. Updated as each piece lands.

## Started 2026-12-10 (overnight, while Jakob slept)

Jakob asked for everything that doesn't need his approval. The spec gates every epic behind his
sign-off on the Phase 0 audit, so:

- **On `main`** (committed locally, not pushed): the spec, the audit, the draft DESIGN.md
  additions, and the copy lint. None of it changes the app.
- **On their own local branches**, built ahead of the gate so they're ready the moment he
  signs off. Each one is safe to delete if he wants changes.

| Branch | What | State |
| --- | --- | --- |
| `main` | Spec, audit, design additions draft, copy lint | Done |

## Waiting on Jakob

1. The audit's section 5 decisions (`docs/audit/2026-12-design-audit.md`).
2. Spec questions Q1 to Q16 (spec section 9). Defaults are being used meanwhile.

## Next steps

1. After the audit sign-off: merge `phase0-fixes`, update DESIGN.md / WRITING.md /
   ARCHITECTURE.md from the decisions, then merge the Epic C branch.
