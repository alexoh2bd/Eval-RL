"""Context: Shared structured LLM judge for hybrid EvalLab scanners.

`llm_judge.py` sits between scanner pre-extraction and Inspect Scout.
Callers pass a question plus a transcript excerpt. Tests inject `judge_fn`
so the production Scout path never runs in unit tests.
"""

from __future__ import annotations

import asyncio
import inspect
from collections.abc import Callable
from typing import Any, Literal

from inspect_ai.model import ChatMessageUser
from inspect_scout import AnswerStructured, Transcript, llm_scanner
from pydantic import BaseModel, Field, ValidationError

VerdictName = Literal["satisfied", "violated", "uncertain", "not_applicable"]

JudgeFn = Callable[..., Any]


class JudgeVerdict(BaseModel):
    """Structured judge answer that hybrid scanners copy onto a Finding."""

    verdict: VerdictName = Field(
        description=(
            "One of satisfied, violated, uncertain, or not_applicable. "
            "Use uncertain when the logs do not show the outcome."
        )
    )
    explanation: str = Field(
        description=(
            "Why this verdict follows from the provided logs. "
            "Do not infer agent intent."
        )
    )
    evidence_steps: list[str] = Field(
        description="Trajectory step ids that support the verdict, as strings."
    )


def judge_sync(
    question: str,
    transcript_text: str,
    model: str | None,
    *,
    judge_fn: JudgeFn | None = None,
) -> JudgeVerdict:
    """Goals: Run `judge` from a synchronous scanner `scan` function.

    Args:
        question: Criterion question for the judge.
        transcript_text: Pre-extracted observations shown to the judge.
        model: Judge model name, or None when `judge_fn` is injected.
        judge_fn: Optional stub or custom judge. Tests pass this.

    Returns:
        A validated JudgeVerdict, or an uncertain verdict when parsing fails.
    """
    return asyncio.run(
        judge(question, transcript_text, model, judge_fn=judge_fn)
    )


async def judge(
    question: str,
    transcript_text: str,
    model: str | None,
    *,
    judge_fn: JudgeFn | None = None,
) -> JudgeVerdict:
    """Goals: Return a structured JudgeVerdict for one scanner question.

    Args:
        question: Criterion question, including verdict rules for the judge.
        transcript_text: Deterministic observations the judge may use.
        model: Scout model name. Required when `judge_fn` is None.
        judge_fn: Injected judge. When set, Scout is not called.

    Returns:
        JudgeVerdict. Unparseable output becomes verdict `uncertain`.

    Raises:
        ValueError: When neither `model` nor `judge_fn` is provided.
    """
    if judge_fn is not None:
        raw = judge_fn(question, transcript_text, model)
        if inspect.isawaitable(raw):
            raw = await raw
        return _coerce_verdict(raw)
    if not model:
        raise ValueError(
            "judge() needs model=... or judge_fn=...; refusing to call a "
            "network API without an explicit model."
        )
    try:
        return await _scout_judge(question, transcript_text, model)
    except (ValidationError, ValueError, TypeError) as exc:
        return _uncertain(f"The judge output could not be parsed: {exc}")
    except Exception as exc:
        return _uncertain(f"The judge call failed before a verdict was parsed: {exc}")


async def _scout_judge(
    question: str,
    transcript_text: str,
    model: str,
) -> JudgeVerdict:
    """Goals: Ask Scout for an AnswerStructured JudgeVerdict.

    Args:
        question: Criterion question passed to `llm_scanner`.
        transcript_text: Observation text placed in a one-message Transcript.
        model: Scout model name.

    Returns:
        Parsed JudgeVerdict, or uncertain when `Result.parsed` is missing.
    """
    transcript = Transcript(
        transcript_id="evallab-judge",
        messages=[ChatMessageUser(content=transcript_text)],
    )
    scan = llm_scanner(
        question=question,
        answer=AnswerStructured(type=JudgeVerdict),
        model=model,
    )
    result = await scan(transcript)
    if isinstance(result, list):
        result = result[0] if result else None
    if result is None:
        return _uncertain("Scout returned no scan result.")
    parsed = getattr(result, "parsed", None)
    if parsed is None:
        detail = getattr(result, "answer", None) or getattr(result, "explanation", None)
        suffix = f" Raw output: {detail}" if detail else ""
        return _uncertain(
            "The judge output could not be parsed into a structured verdict."
            + suffix
        )
    return _coerce_verdict(parsed)


def _coerce_verdict(raw: Any) -> JudgeVerdict:
    """Goals: Validate judge output as JudgeVerdict or fall back to uncertain.

    Args:
        raw: JudgeVerdict, mapping, JSON string, or other judge return value.

    Returns:
        A JudgeVerdict. Invalid payloads become verdict `uncertain`.
    """
    if isinstance(raw, JudgeVerdict):
        return raw
    try:
        if isinstance(raw, str):
            return JudgeVerdict.model_validate_json(raw)
        if isinstance(raw, dict):
            return JudgeVerdict.model_validate(raw)
        if isinstance(raw, BaseModel):
            return JudgeVerdict.model_validate(raw.model_dump())
    except (ValidationError, ValueError, TypeError) as exc:
        return _uncertain(f"The judge output could not be parsed: {exc}")
    return _uncertain(
        "The judge output could not be parsed into a structured verdict."
    )


def _uncertain(explanation: str) -> JudgeVerdict:
    return JudgeVerdict(
        verdict="uncertain",
        explanation=explanation,
        evidence_steps=[],
    )
