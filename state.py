"""Typed state for the arch-forensics LangGraph.

The slug is the idempotency key. Every node reads/writes a slice of this state;
nodes are content-hash cached so re-runs converge. Nothing here is rendered
directly — the renderer consumes only the anonymized projection (see I2).
"""
from __future__ import annotations

from typing import Literal, Optional, TypedDict

Severity = Literal["critical", "high", "medium", "low"]
TriState = Literal["observed", "inferred", "unknown"]


class EvidencePair(TypedDict):
    """Invariant I2 — dual representation.

    `verbatim` is internal-only and drives the grounding gate (I1).
    `paraphrase` is the ONLY field the renderer may emit.
    """
    verbatim: str          # exact review/website fragment; NEVER rendered
    paraphrase: str        # de-identified, reverse-search-proof; published
    review_ref: str        # internal provenance: f"{author_hash}:{date}"


class WebsiteProfile(TypedDict):
    domain: str
    claimed_value: str             # verbatim value-prop spans from the site
    services: list[str]
    tech_signals: list[str]        # booking widget, payment, portal links, etc.


class Symptom(TypedDict):
    cluster: str                   # human-readable theme
    frequency: int                 # reviews hitting this theme
    total_analyzed: int
    severity: Severity
    evidence: list[EvidencePair]


class Capability(TypedDict):
    name: str
    description: str
    heat: float                    # 0..1, frequency*severity over bound symptoms
    bound_symptoms: list[str]      # Symptom.cluster keys


class ValueStream(TypedDict):
    name: str
    stages: list[str]              # customer-journey stages


class SurfaceItem(TypedDict):
    system: str                    # e.g. "online booking", "lead system-of-record"
    state: TriState
    note: str                      # what was observed / why inferred / why unknown
    evidence: list[EvidencePair]   # required for `observed` + `inferred`


class ArchitectureIssue(TypedDict):
    statement: str                 # architecture-level root cause, not an ops gripe
    bound_capabilities: list[str]  # Capability.name; gate requires >= 2 hot
    rationale: str


class Opportunity(TypedDict):
    capability: str                # Capability.name it closes
    building_block: str            # generic, failure-type-keyed (not industry)
    requirement: str               # derived requirement text
    evidence: list[EvidencePair]


class MatrixRow(TypedDict):
    """One row of the Requirements-Management traceability spine."""
    symptom: str
    capability: str
    architecture_issue: str
    requirement: str
    solution_block: str
    evidence: EvidencePair         # grounded provenance for the whole row


class State(TypedDict, total=False):
    # identity / input
    slug: str                      # internal key; never published
    sector: str
    domain: str
    rating: float
    metro_tier: str
    # raw + scanned
    negatives_path: str
    haystack: str                  # normalized grounding corpus (reviews+site)
    website: WebsiteProfile
    # derived TOGAF substance
    symptoms: list[Symptom]
    capabilities: list[Capability]
    value_streams: list[ValueStream]
    surface: list[SurfaceItem]
    architecture_issue: ArchitectureIssue
    opportunities: list[Opportunity]
    matrix: list[MatrixRow]
    # gates
    grounding_report: dict         # {kept, dropped, drop_ratio}
    leak_report: dict              # {leaks: [...], passed: bool}
    # anonymized projection (the ONLY thing render sees)
    composite_descriptor: str      # "a 4.1-star exotic-car dealer in a US coastal metro"
    # outputs
    report_pdf: Optional[str]
    report_md: Optional[str]
