"""Compare three fictional answers to a single technical question."""

import argparse
import json
from math import isfinite

from fastapi import HTTPException

from app.ai.provider import create_provider
from app.core import settings
from app.schemas.evaluation import AssessmentInput
from app.services.evaluation import assess

PROMPT = "How would you process a CSV file that is larger than available RAM and verify the result?"
ANSWERS = {
    "strong": (
        "I would read the file with a streaming CSV reader and yield one parsed row at a time. "
        "I would validate the header, report malformed rows with their line numbers, and write valid rows "
        "in bounded batches. I would test empty and malformed inputs, compare output row counts and totals "
        "against a small reference, and measure peak RSS on a file larger than RAM."
    ),
    "average": "I would use a generator to read rows one at a time and test it on a large file.",
    "weak": "I would read the whole file into a list and increase memory if it crashes.",
}
MAX_RESERVED_UNITS = 32_000


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--live", action="store_true", help="Call a live provider with the three fictional answers")
    parser.add_argument("--provider", choices=("gemini", "openai"), help="Override the live provider")
    args = parser.parse_args()
    if args.provider and not args.live:
        parser.error("--provider requires --live")

    mode = args.provider or (settings.ai_mode if settings.ai_mode != "mock" else "openai")
    provider_label = {"gemini": "Gemini", "openai": "OpenAI"}[mode]
    try:
        provider = create_provider(mode if args.live else "mock")
    except ValueError as error:
        print(f"Live {provider_label} not verified. {error}.")
        return 2
    model = settings.gemini_model if mode == "gemini" else settings.openai_model
    reserved = 0

    def charge(units: int) -> None:
        nonlocal reserved
        if reserved + units > MAX_RESERVED_UNITS:
            raise HTTPException(409, "The benchmark request budget was reached.")
        reserved += units

    results = {}
    try:
        for label, answer in ANSWERS.items():
            feedback = assess(
                provider, AssessmentInput(prompt=PROMPT, answer=answer, category="technical"), charge=charge,
                interview_context={"role": "Python", "level": "Entry", "difficulty": "Medium"},
            )
            assert feedback.source == provider.source and isfinite(feedback.overall)
            results[label] = {
                "overall": feedback.overall,
                "criteria": feedback.assessment.scores.model_dump(),
                "strengths": feedback.assessment.strengths,
                "weaknesses": feedback.assessment.weaknesses,
            }
    except HTTPException as error:
        print(f"Scoring check could not complete. HTTP {error.status_code}. {error.detail}")
        return 2

    ordered = results["strong"]["overall"] > results["average"]["overall"] > results["weak"]["overall"]
    print(json.dumps({
        "mode": f"live {provider_label}" if args.live else "Demo mode, synthetic scores",
        "model": model if args.live else None,
        "prompt": PROMPT,
        "results": results,
        "ordering": ("pass" if ordered else "review required") if args.live else "not evaluated in demo mode",
        "reserved_budget_units": reserved,
    }, indent=2))
    return int(args.live and not ordered)


if __name__ == "__main__":
    raise SystemExit(main())
