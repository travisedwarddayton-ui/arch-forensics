# arch-forensics — engineering design

**A forensic enterprise-architecture content engine.** Mines the totality of a
business's Google reviews + its public website, then produces an *anonymized,
grounded TOGAF teardown* — a written report that diagnoses the **architectural
issue** behind the business's failure modes and prescribes a target architecture.

Output is **public authority content** (the Todd-Grande growth model applied to
enterprise architecture), never sent to the analyzed company. Identity is always
obscured; symptoms are always real and grounded.

This repo reuses, does not fork, the `client-research` scraper and the
`quote-engine` grounding gate. The new work is: an automated symptom-miner, the
TOGAF-substance derivation graph, a dual-representation evidence layer, and an
anonymization gate.

---

## 0. The two invariants (non-negotiable)

These are HARD gates, in the same category as a safety refusal.

### I1 — Grounding (reuse of `quote-engine/finalize_batch.py`)
Every published claim must trace to a **verbatim n-gram** from a real review or a
verbatim span from the website. The `norm()` / `grounded()` functions transfer
unchanged (generalized into `lib/grounding.py`). A claim that fails grounding is
**dropped**, never softened. If the drop rate on a derived section exceeds a
threshold, the upstream node re-runs with the failures as feedback (refine loop).

### I2 — Anonymization (new)
Public content + verbatim quotes are in tension: a verbatim quote is reverse-
searchable and de-anonymizes the company. Resolution = **dual representation**.
Every piece of evidence is an `EvidencePair`:

```
EvidencePair = {
  "verbatim":  str,   # internal only. Drives I1. NEVER rendered.
  "paraphrase": str,  # published. Preserves meaning, defeats reverse-search.
  "review_ref": str,  # internal provenance (author hash + date)
}
```

- The grounding gate (I1) runs on `verbatim`.
- The renderer may ONLY emit `paraphrase`.
- A **leak-check gate** blocks rendering if any `verbatim` string, any business
  name/domain/phone/address, or any uniquely-identifying detail appears in the
  render. Zero leaks or the report does not ship.

Anonymization also covers business identity: a stable internal `slug` maps to a
published **composite descriptor** ("a 4.1-star exotic-car dealer in a U.S.
coastal metro") generated from sector + rating band + metro tier — never the name.

---

## 1. TOGAF substance (what each ADM phase actually produces)

Scope = **grounded subset** of the ADM. We do NOT attempt phases that require an
internal baseline we cannot observe (C/D full, F, G, H) — asserting those from
reviews would be fabrication. Each phase below lists its **substance** (real EA
artifacts, not prose) and its **grounding source**.

| ADM phase | Substance produced | Grounded in |
|---|---|---|
| **Preliminary** | Tailored business-capability taxonomy for THIS business type (derived, never hardcoded — see anti-overfitting). | website services list + sector |
| **A — Vision** | **Vision delta**: claimed value proposition (website, verbatim) vs delivered value (review symptom clusters). Stakeholder map (customer personas derived from reviews). Candidate architecture-problem statement. | website ∧ reviews |
| **B — Business Architecture** | (a) **Capability model** — business decomposed into capabilities. (b) **Value streams** — the customer journey stages. (c) **Capability heat map** — each capability scored by review-evidenced failure (frequency × severity). (d) capability→evidence bindings. | symptom clusters + website |
| **C/D — IS/Tech surface** | **Tri-stated** observable systems surface: OBSERVED (site shows a booking widget; reviews name "the portal"), INFERRED (no follow-up after enquiry ⇒ likely no lead-management system-of-record — flagged hypothesis), UNKNOWN (explicitly enumerated out-of-scope, so nothing is invented). | website tech signals + review mentions |
| **(diagnosis)** | **The architecture issue** — the root-cause case. Not an ops complaint ("phones unanswered") but an architecture statement ("customer communication is point-to-point and human-mediated with no system of record; every channel is a single point of failure"). Must bind ≥2 hot capabilities. | derived from B + C/D, gated |
| **E — Opportunities & Solutions** | Target-architecture **capability increments**. Each opportunity binds: failing capability → evidence → an **architecture building block** (e.g. "lead system-of-record + automated follow-up SLA") → derived requirement. | building-block library, selected by evidence |
| **Requirements Mgmt (spine)** | **Traceability matrix**: Symptom → Capability gap → Architecture issue → Requirement → Solution building block. Every row carries grounded provenance or it is dropped. This matrix IS the forensic spine and the anti-hallucination structure. | all of the above |

**Anti-overfitting (HARD):** capabilities, value streams, and building blocks are
*derived per business* by the LLM from grounded inputs, then validated — they are
NOT a hardcoded taxonomy per vertical. The building-block library is keyed by
*capability-failure type* (generic), not by industry. Must validate on N>1
genuinely different business types (e.g. a dealer AND a clinic) before it's real.

---

## 2. Graph (LangGraph — genuine generate→evaluate→refine, not a router)

State is a TypedDict; the slug is the idempotency key; every node is content-hash
cached so re-runs converge. Resumable from any node.

```
scrape_reviews ─▶ scan_website ─▶ mine_symptoms ─┐
                                                  ▼
                                       build_capability_model
                                                  ▼
                                          heat_map (deterministic)
                                                  ▼
                                      derive_baseline_surface (tri-state)
                                                  ▼
                        ┌──────── diagnose_architecture_issue ◀─┐
                        │   (refine if issue binds <2 hot caps)  │
                        └────────────────┬───────────────────────┘
                                         ▼
                                  opportunities
                                         ▼
                              build_traceability_matrix
                                         ▼
                    ┌──── GROUNDING GATE (I1) ────┐
                    │  drop ungrounded rows;       │
                    │  if drop% > τ ⇒ re-mine ─────┘ (loop to mine_symptoms)
                    ▼
              anonymize  (build paraphrases + composite descriptor)
                    ▼
        ┌──── LEAK-CHECK GATE (I2) ────┐
        │  0 verbatim / identity leaks  │ (block render until clean)
        └──────────┬────────────────────┘
                   ▼
            render_report  (output-as-node: PDF + Markdown/blog)
                   ▼
            ingest_falkor  (output-as-node: extend client_research graph)
```

### Node contracts

| node | in → out | model | gate / loop |
|---|---|---|---|
| `scrape_reviews` | slug → `negatives.json` | — (wraps existing `.mjs`) | reuse verify-landing |
| `scan_website` | domain → `WebsiteProfile{claimed_value, services[], tech_signals[]}` | fetch + Qwen extract | — |
| `mine_symptoms` | negatives → `Symptom[]{cluster, frequency, severity, evidence:EvidencePair[]}` | Qwen | replaces manual MINING_PROMPT |
| `build_capability_model` | symptoms ∧ website → `Capability[]`, `ValueStream[]` | Qwen | validate caps cover all symptoms |
| `heat_map` | symptoms ∧ caps → scored `Capability[].heat` | deterministic | — |
| `derive_baseline_surface` | website ∧ symptoms → `Surface{observed[],inferred[],unknown[]}` | Qwen | every item tagged tri-state |
| `diagnose_architecture_issue` | B ∧ C/D → `ArchitectureIssue{statement, bound_capabilities[]}` | Qwen | **refine** until ≥2 hot caps bound w/ grounded evidence |
| `opportunities` | issue ∧ caps → `Opportunity[]{capability, building_block, requirement, evidence}` | Qwen + lib | distinct per capability |
| `build_traceability_matrix` | all → `MatrixRow[]` | deterministic | assembles spine |
| `grounding_gate` | matrix → matrix′ + report | reuse `grounded()` | **drop** rows; loop if drop%>τ |
| `anonymize` | matrix′ → paraphrases + descriptor | Qwen | — |
| `leak_check` | render-input → pass/fail | deterministic + Qwen check | **block** on any leak |
| `render_report` | sections → `report.pdf`, `report.md` | template + weasyprint | — |
| `ingest_falkor` | matrix → graph | falkordb SDK | idempotent MERGE |

---

## 3. FalkorDB schema extension (graph `client_research`)

Adds the architecture layer above the existing `Client/Gap/Quote/Review`:

```
(:Client)-[:HAS_CAPABILITY]->(:Capability {name, heat})
(:Capability)-[:FAILS_AT]->(:Gap)                    # reuse existing Gap
(:Client)-[:HAS_VALUE_STREAM]->(:ValueStream {stages})
(:Client)-[:DIAGNOSED_WITH]->(:ArchitectureIssue {statement})
(:ArchitectureIssue)-[:BINDS]->(:Capability)
(:Client)-[:HAS_OPPORTUNITY]->(:Opportunity {building_block, requirement})
(:Opportunity)-[:CLOSES]->(:Capability)
(:Opportunity)-[:DERIVES]->(:Requirement {text})
(:Requirement)-[:TRACES_TO]->(:Gap)                  # the spine, in-graph
```

The traceability matrix becomes a queryable subgraph — cross-business pattern
mining ("which architecture issue recurs across verticals?") is then free, and
feeds future content.

---

## 4. What this turn delivers vs. defers

- **This increment:** project skeleton, `state.py` (typed state + `EvidencePair`),
  `lib/grounding.py` (generalized invariant I1), this design.
- **Next:** node implementations in dependency order — `scan_website`,
  `mine_symptoms` (the automated replacement for the manual step) first, since they
  unblock everything; then capability/heat/diagnosis; then anonymize + render.
- **Validation before "done":** run end-to-end on the existing `turopark` (clinic)
  corpus AND one luxury-dealer corpus already on disk — two genuinely different
  business types — to prove the derivation generalizes and doesn't overfit.

Nothing is simulated. Un-built nodes raise `NotImplementedError` until wired to
real data + real model calls.
