# Medical Claim Appeals — Multi-Agent AI System

A portfolio project that demonstrates an **Agentic AI architecture for healthcare
Revenue Cycle Management (RCM)**. It takes a denied insurance claim and runs it
through a pipeline of specialized AI agents that retrieve relevant payer
policies, reason over a clinical knowledge graph, draft an appeal letter, and
validate the output before it would ever reach a human.

---

## Why this project

I built this while preparing for an AI Architect interview in healthcare RCM.
The job description called for experience with:

| Job requirement                              | Where it shows up here                              |
|----------------------------------------------|------------------------------------------------------|
| Agentic AI / multi-agent orchestration       | `agents/` — 5 specialized agents + an orchestrator   |
| Large Language Models (LLMs)                 | `llm/claude_client.py` — Anthropic Claude wrapper    |
| Retrieval-Augmented Generation (RAG)         | `rag/retriever.py` — TF-IDF retrieval over policies  |
| Knowledge Graphs (Neo4j)                     | `kg/graph_builder.py` — NetworkX KG (Neo4j-shaped)   |
| Healthcare RCM (appeals, prior auth)         | `data/` + `agents/appeal_drafter.py`                 |
| Guardrails / hallucination mitigation        | `agents/validator.py`                                |
| Observability                                | Structured JSON logging to `logs/run.jsonl`          |
| Python / distributed-systems mindset         | Agents communicate via typed messages, not globals   |

I used NetworkX instead of Neo4j and TF-IDF instead of a vector DB on purpose:
the architectural *shape* is identical, the substitutions are one-file swaps,
and the project runs locally with no infrastructure. Migration notes are in
`architecture.md`.

---

## What it does

**Input:** a denied claim (denial code, CPT code, payer, patient context) plus a
clinical note explaining why the procedure was medically necessary.

**Pipeline:**

```
              ┌──────────────────────┐
              │  Intake Agent        │  parses the denial letter
              └──────────┬───────────┘
                         │
              ┌──────────▼───────────┐
              │  Policy Retriever    │  RAG over payer policy docs
              └──────────┬───────────┘
                         │
              ┌──────────▼───────────┐
              │  KG Reasoner         │  walks the clinical KG
              └──────────┬───────────┘
                         │
              ┌──────────▼───────────┐
              │  Appeal Drafter      │  LLM call → appeal letter
              └──────────┬───────────┘
                         │
              ┌──────────▼───────────┐
              │  Validator           │  guardrails / hallucination checks
              └──────────┬───────────┘
                         │
                    final appeal
```

**Output:** a structured appeal package — the drafted letter, the policies it
cites, the KG paths it relied on, and a validation report.

---

## What I would build next

This is a demo, not a production system. The realistic next steps — and the
things I would want to discuss in an interview — are:

1. **Replace NetworkX with Neo4j.** The `kg/graph_builder.py` interface is
   intentionally narrow (3 methods) so it can be swapped for a real Cypher
   client without touching the agents.
2. **Replace TF-IDF with a vector store** (OpenSearch, pgvector, or AWS
   Bedrock Knowledge Bases). Same `retrieve(query, k)` interface.
3. **Move orchestration to a workflow engine** (Step Functions, Temporal, or
   LangGraph). Right now `main.py` is a synchronous loop — fine for a demo,
   not for 100k+ decisions/month.
4. **Add per-agent observability** (OpenTelemetry traces, token usage, latency
   histograms per agent type).
5. **Real evaluation harness.** Golden-set claims with expected citations, run
   on every commit, fail the build on regressions.

---

## File layout

```
medical_appeals_ai/
├── README.md                  # this file
├── architecture.md            # design decisions, scaling notes, migration paths
├── requirements.txt
├── main.py                    # orchestrator / entry point
├── agents/
│   ├── base_agent.py          # shared Agent base class + message types
│   ├── intake.py              # parses the denial letter
│   ├── policy_retriever.py    # calls the RAG layer
│   ├── kg_reasoner.py         # walks the knowledge graph
│   ├── appeal_drafter.py      # LLM-driven appeal letter generation
│   └── validator.py           # guardrails over the drafted appeal
├── llm/
│   └── claude_client.py       # Anthropic SDK wrapper with mock fallback
├── rag/
│   └── retriever.py           # TF-IDF retriever over payer policies
├── kg/
│   └── graph_builder.py       # NetworkX-backed clinical knowledge graph
├── data/
│   ├── claims/claim_001.json
│   ├── clinical_notes/note_001.txt
│   └── policies/*.txt         # mock payer medical-necessity policies
└── logs/                      # JSONL run logs end up here
```
