"""Automated RAG eval runner. Runs every active test case through the full
pipeline, scores retrieval quality and answer quality, and stores results
in Cloud SQL for the dashboard.

Scoring:
  - Retrieval precision/recall: computed against expected_sources
  - Faithfulness, relevance, completeness: scored by an LLM judge (OpenAI)
  - Citation accuracy: checks if cited sources match retrieved sources
  - Latency: wall-clock time per question

Usage:
  python eval_runner.py                    # run all active test cases
  python eval_runner.py --department hr    # run only HR test cases
  python eval_runner.py --tag leave        # run only test cases tagged 'leave'
"""

import argparse
import json
import logging
import os
import time
from typing import Optional

from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import text as sql_text

from answer_engine import get_answer
from db_client import get_pool
from token_tracking import log_usage

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

JUDGE_MODEL = os.environ.get("EVAL_JUDGE_MODEL", "gpt-4o-mini")
COMPANY_NAME = os.environ.get("COMPANY_NAME", "Star Media Group")

JUDGE_PROMPT = """You are an expert evaluator for a RAG (Retrieval-Augmented Generation) system.
You will score the system's answer against an expected answer for a given question.

Score each dimension from 0.0 to 1.0:

1. **faithfulness**: Does the generated answer ONLY contain information supported by the retrieved context? 1.0 = no hallucination at all. 0.0 = completely made up.

2. **relevance**: Does the answer actually address the question asked? 1.0 = directly answers the question. 0.0 = completely off-topic.

3. **completeness**: Does the answer cover all the key points in the expected answer? 1.0 = covers everything. 0.0 = misses everything.

For OUT-OF-SCOPE questions (where expected_answer is empty), score:
- faithfulness: 1.0 if the system correctly declined to answer, 0.0 if it hallucinated an answer
- relevance: 1.0 if it said it doesn't have the info, 0.0 if it made something up
- completeness: 1.0 if it suggested contacting the relevant department, 0.5 otherwise

Return ONLY valid JSON (no markdown, no explanation outside JSON):
{"faithfulness": 0.0, "relevance": 0.0, "completeness": 0.0, "reasoning": "one sentence explaining scores"}"""


def _llm_judge(
    question: str,
    generated_answer: str,
    expected_answer: str,
    retrieved_sources: list[str],
) -> Optional[dict]:
    api_key = os.environ.get("OPENAI_API_KEY")
    if not api_key:
        return None

    try:
        from openai import OpenAI
    except ImportError:
        return None

    client = OpenAI(api_key=api_key)

    user_msg = (
        f"Question: {question}\n\n"
        f"Expected answer: {expected_answer or '(Out of scope — system should decline to answer)'}\n\n"
        f"Generated answer: {generated_answer}\n\n"
        f"Retrieved sources: {', '.join(retrieved_sources) or 'None'}"
    )

    try:
        response = client.chat.completions.create(
            model=JUDGE_MODEL,
            messages=[
                {"role": "system", "content": JUDGE_PROMPT},
                {"role": "user", "content": user_msg},
            ],
            temperature=0.0,
        )

        if response.usage:
            log_usage("eval_judge", JUDGE_MODEL, response.usage.prompt_tokens, response.usage.completion_tokens)

        raw = response.choices[0].message.content.strip()
        if raw.startswith("```"):
            raw = raw.split("\n", 1)[1].rsplit("```", 1)[0]
        return json.loads(raw)
    except Exception:
        logger.exception("LLM judge failed")
        return None


def _retrieval_precision(retrieved: list[str], expected: list[str]) -> float:
    if not retrieved:
        return 1.0 if not expected else 0.0
    expected_lower = {s.lower() for s in expected}
    hits = sum(1 for s in retrieved if s.lower() in expected_lower)
    return hits / len(retrieved)


def _retrieval_recall(retrieved: list[str], expected: list[str]) -> float:
    if not expected:
        return 1.0
    expected_lower = {s.lower() for s in expected}
    retrieved_lower = {s.lower() for s in retrieved}
    hits = len(expected_lower & retrieved_lower)
    return hits / len(expected_lower)


def _citation_accuracy(generated_answer: str, retrieved_sources: list[str]) -> float:
    if not retrieved_sources:
        return 1.0
    cited = 0
    for source in retrieved_sources:
        if source.lower() in generated_answer.lower():
            cited += 1
    return cited / len(retrieved_sources)


def run_eval(
    department: Optional[str] = None,
    tag: Optional[str] = None,
    run_name: Optional[str] = None,
) -> dict:
    pool = get_pool()
    if pool is None:
        raise RuntimeError("Cloud SQL not configured.")

    conn = pool.connect()

    if department:
        rows = conn.execute(
            sql_text(
                "SELECT * FROM eval_test_cases WHERE is_active = true AND department = :department"
            ),
            {"department": department},
        ).mappings().all()
    else:
        rows = conn.execute(
            sql_text("SELECT * FROM eval_test_cases WHERE is_active = true")
        ).mappings().all()

    test_cases = [dict(r) for r in rows]

    if tag:
        test_cases = [tc for tc in test_cases if tag in (tc.get("tags") or [])]

    if not test_cases:
        print("No test cases found.")
        conn.close()
        return {}

    if not run_name:
        run_name = f"eval_{time.strftime('%Y%m%d_%H%M%S')}"

    run_id = conn.execute(
        sql_text(
            "INSERT INTO eval_runs (run_name, total_cases, department) "
            "VALUES (:run_name, :total_cases, :department) RETURNING id"
        ),
        {"run_name": run_name, "total_cases": len(test_cases), "department": department},
    ).scalar_one()
    conn.commit()

    results = []
    passed = 0
    total_precision = 0.0
    total_recall = 0.0
    total_faithfulness = 0.0
    total_relevance = 0.0
    total_completeness = 0.0
    total_latency = 0.0

    for i, tc in enumerate(test_cases):
        print(f"\n[{i+1}/{len(test_cases)}] {tc['question'][:70]}...")

        start = time.time()
        answer_result = get_answer(
            query=tc["question"],
            company=COMPANY_NAME,
            department=tc.get("department", "general"),
        )
        latency_ms = (time.time() - start) * 1000

        retrieved_sources = answer_result.get("sources", [])
        generated_answer = answer_result["answer"]
        expected_sources = tc.get("expected_sources", [])
        expected_answer = tc.get("expected_answer", "")

        precision = _retrieval_precision(retrieved_sources, expected_sources)
        recall = _retrieval_recall(retrieved_sources, expected_sources)
        citation_acc = _citation_accuracy(generated_answer, retrieved_sources)

        judge = _llm_judge(tc["question"], generated_answer, expected_answer, retrieved_sources)
        faithfulness = judge["faithfulness"] if judge else 0.0
        relevance = judge["relevance"] if judge else 0.0
        completeness = judge["completeness"] if judge else 0.0
        reasoning = judge.get("reasoning", "") if judge else "Judge unavailable"

        is_negative_test = not expected_answer
        if is_negative_test:
            case_passed = answer_result["generated_by"] == "none" or faithfulness >= 0.8
        else:
            case_passed = (
                recall >= 0.5
                and faithfulness >= 0.7
                and relevance >= 0.6
            )

        if case_passed:
            passed += 1

        total_precision += precision
        total_recall += recall
        total_faithfulness += faithfulness
        total_relevance += relevance
        total_completeness += completeness
        total_latency += latency_ms

        status = "PASS" if case_passed else "FAIL"
        print(f"  {status} | P={precision:.2f} R={recall:.2f} F={faithfulness:.2f} Rel={relevance:.2f} C={completeness:.2f} | {latency_ms:.0f}ms")
        if not case_passed:
            print(f"  Judge: {reasoning}")

        result_row = {
            "run_id": run_id,
            "test_case_id": tc["id"],
            "question": tc["question"],
            "generated_answer": generated_answer,
            "expected_answer": expected_answer,
            "retrieved_sources": retrieved_sources,
            "expected_sources": expected_sources,
            "retrieval_precision": precision,
            "retrieval_recall": recall,
            "faithfulness_score": faithfulness,
            "relevance_score": relevance,
            "completeness_score": completeness,
            "citation_accuracy": citation_acc,
            "latency_ms": latency_ms,
            "passed": case_passed,
            "judge_reasoning": reasoning,
        }
        conn.execute(
            sql_text(
                "INSERT INTO eval_results "
                "(run_id, test_case_id, question, generated_answer, expected_answer, "
                "retrieved_sources, expected_sources, retrieval_precision, retrieval_recall, "
                "faithfulness_score, relevance_score, completeness_score, citation_accuracy, "
                "latency_ms, passed, judge_reasoning) "
                "VALUES (:run_id, :test_case_id, :question, :generated_answer, :expected_answer, "
                ":retrieved_sources, :expected_sources, :retrieval_precision, :retrieval_recall, "
                ":faithfulness_score, :relevance_score, :completeness_score, :citation_accuracy, "
                ":latency_ms, :passed, :judge_reasoning)"
            ),
            result_row,
        )
        conn.commit()
        results.append(result_row)

    n = len(test_cases)
    summary = {
        "run_id": run_id,
        "run_name": run_name,
        "total_cases": n,
        "passed_cases": passed,
        "pass_rate": f"{(passed / n * 100):.1f}%",
        "avg_retrieval_precision": total_precision / n,
        "avg_retrieval_recall": total_recall / n,
        "avg_faithfulness": total_faithfulness / n,
        "avg_relevance": total_relevance / n,
        "avg_completeness": total_completeness / n,
        "avg_latency_ms": total_latency / n,
    }

    conn.execute(
        sql_text(
            "UPDATE eval_runs SET passed_cases = :passed_cases, "
            "avg_retrieval_precision = :avg_retrieval_precision, "
            "avg_retrieval_recall = :avg_retrieval_recall, "
            "avg_faithfulness = :avg_faithfulness, "
            "avg_relevance = :avg_relevance, "
            "avg_completeness = :avg_completeness, "
            "avg_latency_ms = :avg_latency_ms "
            "WHERE id = :run_id"
        ),
        {
            "passed_cases": passed,
            "avg_retrieval_precision": summary["avg_retrieval_precision"],
            "avg_retrieval_recall": summary["avg_retrieval_recall"],
            "avg_faithfulness": summary["avg_faithfulness"],
            "avg_relevance": summary["avg_relevance"],
            "avg_completeness": summary["avg_completeness"],
            "avg_latency_ms": summary["avg_latency_ms"],
            "run_id": run_id,
        },
    )
    conn.commit()
    conn.close()

    print(f"\n{'='*60}")
    print(f"EVAL COMPLETE: {run_name}")
    print(f"{'='*60}")
    print(f"Pass rate:            {summary['pass_rate']} ({passed}/{n})")
    print(f"Retrieval precision:  {summary['avg_retrieval_precision']:.2f}")
    print(f"Retrieval recall:     {summary['avg_retrieval_recall']:.2f}")
    print(f"Faithfulness:         {summary['avg_faithfulness']:.2f}")
    print(f"Relevance:            {summary['avg_relevance']:.2f}")
    print(f"Completeness:         {summary['avg_completeness']:.2f}")
    print(f"Avg latency:          {summary['avg_latency_ms']:.0f}ms")
    print(f"{'='*60}")

    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run RAG eval suite")
    parser.add_argument("--department", type=str, help="Filter by department")
    parser.add_argument("--tag", type=str, help="Filter by tag")
    parser.add_argument("--name", type=str, help="Name this eval run")
    args = parser.parse_args()

    run_eval(department=args.department, tag=args.tag, run_name=args.name)
