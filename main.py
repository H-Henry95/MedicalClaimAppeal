"""
Pipeline orchestrator.

Wires the agents together and runs them in order on a single claim. In
production this orchestration would live in a workflow engine (Step
Functions, Temporal, LangGraph). Here it's just a synchronous loop, which
is the right level of complexity for a demo and makes the data flow obvious.

Usage:
    python main.py --claim data/claims/claim_001.json
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from agents.appeal_drafter import AppealDrafterAgent
from agents.base_agent import PipelineMessage
from agents.intake import IntakeAgent
from agents.kg_reasoner import KGReasonerAgent
from agents.policy_retriever import PolicyRetrieverAgent
from agents.validator import ValidatorAgent
from kg.graph_builder import build_demo_graph
from llm.claude_client import ClaudeClient
from rag.retriever import PolicyRetriever


def load_claim(path: Path) -> dict:
    with path.open() as f:
        return json.load(f)


def find_clinical_note(claim: dict, notes_dir: Path) -> str:
    """For the demo we just match the patient_id suffix to the note filename.
    A real system would use a content-store lookup keyed by claim_id."""
    candidates = list(notes_dir.glob("*.txt"))
    if not candidates:
        return ""
    return candidates[0].read_text()


def run_pipeline(
    claim_path: Path,
    policies_dir: Path,
    notes_dir: Path,
    out_dir: Path,
) -> dict:
    claim = load_claim(claim_path)
    clinical_note = find_clinical_note(claim, notes_dir)

    # --- wire up shared services
    llm = ClaudeClient()
    retriever = PolicyRetriever(policies_dir)
    kg = build_demo_graph()

    # --- wire up agents
    agents = [
        IntakeAgent(llm),
        PolicyRetrieverAgent(retriever, top_k=2),
        KGReasonerAgent(kg),
        AppealDrafterAgent(llm),
        ValidatorAgent(),
    ]

    # --- build initial message
    msg = PipelineMessage(
        claim_id=claim["claim_id"],
        claim=claim,
        clinical_note=clinical_note,
    )

    mode = "MOCK_LLM" if llm.mock_mode else f"LIVE ({llm.model})"
    print(f"\n=== Medical Appeals Pipeline ===")
    print(f"claim_id : {msg.claim_id}")
    print(f"run_id   : {msg.run_id}")
    print(f"llm mode : {mode}")
    print(f"agents   : {[a.name for a in agents]}\n")

    # --- run the pipeline
    for agent in agents:
        print(f"  -> running {agent.name} ...")
        msg = agent.run(msg)

    # --- write the final appeal package
    out_dir.mkdir(parents=True, exist_ok=True)
    out_path = out_dir / f"appeal_{msg.claim_id}.json"
    package = {
        "claim_id": msg.claim_id,
        "run_id": msg.run_id,
        "llm_mode": mode,
        "intake_summary": msg.intake_summary,
        "retrieved_policies": [
            {"doc_id": p["doc_id"], "score": p["score"]}
            for p in msg.retrieved_policies
        ],
        "kg_paths": [p["rendered"] for p in msg.kg_paths],
        "appeal_letter": msg.appeal_letter,
        "validation": msg.validation,
        "llm_token_usage": msg.llm_token_usage,
    }
    with out_path.open("w") as f:
        json.dump(package, f, indent=2)

    print(f"\n=== Done ===")
    print(f"appeal package written to: {out_path}")
    print(f"recommendation: {msg.validation['recommendation']}")
    print(f"validation summary: {msg.validation['summary']}\n")

    return package


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run the medical-appeals pipeline.")
    parser.add_argument("--claim", required=True, type=Path,
                        help="path to a claim JSON file")
    parser.add_argument("--policies-dir", default=Path("data/policies"), type=Path)
    parser.add_argument("--notes-dir", default=Path("data/clinical_notes"), type=Path)
    parser.add_argument("--out-dir", default=Path("logs"), type=Path)
    args = parser.parse_args(argv)

    run_pipeline(args.claim, args.policies_dir, args.notes_dir, args.out_dir)
    return 0


if __name__ == "__main__":
    sys.exit(main())
