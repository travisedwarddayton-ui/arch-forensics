"""Invariant I1 — Grounding.

Generalized from quote-engine/finalize_batch.py (norm/grounded), which proved out
on the 48-dealer campaign. A claim is grounded iff a verbatim n-gram of its
evidence appears in the real source text (reviews and/or website). Ungrounded
claims are DROPPED by callers — never softened.

This module is source-agnostic: `haystack` is the normalized concatenation of
every grounding source for a business (negative reviews + scraped website text).
"""
from __future__ import annotations

import re
import unicodedata

_SUBS = (("’", "'"), ("‘", "'"), ("“", '"'), ("”", '"'),
         ("—", "-"), ("–", "-"))


def norm(s: str) -> str:
    """NFKD-fold, unify smart punctuation, strip to [a-z0-9 ], collapse spaces."""
    s = unicodedata.normalize("NFKD", s or "")
    for a, b in _SUBS:
        s = s.replace(a, b)
    return re.sub(r"[^a-z0-9 ]", " ", re.sub(r"\s+", " ", s).strip().lower())


def build_haystack(*sources: str) -> str:
    """Normalized concatenation of all grounding sources for one business."""
    return norm(" \n ".join(sources))


def grounded(claim_evidence: str, haystack: str) -> bool:
    """True iff a verbatim fragment of `claim_evidence` occurs in `haystack`.

    Strategy (identical contract to finalize_batch.grounded):
      1. The real quote is usually the final single-quoted span — check it.
      2. Any other single-quoted fragments.
      3. Fallback: sliding n-gram windows (6,5,4 words) of the whole field.
    A match must be >= 10 normalized chars to count for the quote checks.
    """
    cands = []
    last = claim_evidence.rfind("'")
    if last > 0:
        prev = claim_evidence.rfind("'", 0, last)
        if prev >= 0:
            cands.append(claim_evidence[prev + 1:last])
    cands += re.findall(r"'([^']+)'", claim_evidence)
    for f in cands:
        nf = norm(f)
        if len(nf) >= 10 and nf in haystack:
            return True
    w = norm(claim_evidence).split()
    for n in (6, 5, 4):
        for i in range(len(w) - n + 1):
            if " ".join(w[i:i + n]) in haystack:
                return True
    return False


def gate_rows(rows, evidence_of, haystack, tau=0.34):
    """Apply I1 to an iterable of matrix rows.

    `evidence_of(row)` -> the verbatim evidence string for that row.
    Returns (kept, dropped, drop_ratio). Callers re-run upstream mining when
    drop_ratio > tau (too much ungrounded => the miner hallucinated).
    """
    kept, dropped = [], []
    for row in rows:
        (kept if grounded(evidence_of(row), haystack) else dropped).append(row)
    total = len(kept) + len(dropped)
    return kept, dropped, (len(dropped) / total if total else 0.0)
