"""Seed the eval_test_cases table with golden test cases based on the sample
HR policy documents. Run once after running 002_eval_tables.sql.

Usage: python seed_eval_cases.py
"""

from dotenv import load_dotenv

load_dotenv()

from sqlalchemy import text as sql_text

from db_client import get_pool

TEST_CASES = [
    {
        "question": "How many annual leave days am I entitled to?",
        "expected_answer": "8 days for less than 2 years of service, 12 days for 2 to 5 years, and 16 days for 5 or more years, provided 12 months of continuous service.",
        "expected_sources": ["Employment Act 1955 (Malaysia) - Section 60E"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["leave", "entitlement"],
    },
    {
        "question": "Berapa hari cuti tahunan saya?",
        "expected_answer": "8 hari bagi tempoh perkhidmatan kurang daripada 2 tahun, 12 hari bagi 2 hingga 5 tahun, dan 16 hari bagi 5 tahun atau lebih.",
        "expected_sources": ["Akta Kerja 1955 (Malaysia) - Seksyen 60E"],
        "department": "hr",
        "lang": "bm",
        "difficulty": "easy",
        "tags": ["leave", "entitlement", "bilingual"],
    },
    {
        "question": "How many sick leave days do I get per year?",
        "expected_answer": "14 days per year if not hospitalised, 18 days if employed 2-5 years, 22 days if 5+ years, and up to 60 days if hospitalisation is required.",
        "expected_sources": ["Employment Act 1955 (Malaysia) - Section 60F"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["leave", "sick leave"],
    },
    {
        "question": "What is the maternity leave entitlement?",
        "expected_answer": "98 consecutive days of maternity leave with maternity allowance payable by the employer.",
        "expected_sources": ["Employment Act 1955 (Malaysia) - Section 37"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["leave", "maternity"],
    },
    {
        "question": "What notice period is required for termination if I've worked here for 3 years?",
        "expected_answer": "6 weeks notice is required for employees who have worked 2 to 5 years.",
        "expected_sources": ["Employment Act 1955 (Malaysia) - Section 12"],
        "department": "hr",
        "lang": "en",
        "difficulty": "medium",
        "tags": ["termination", "notice period"],
    },
    {
        "question": "Can I work from home?",
        "expected_answer": "Staff may work from home up to 2 days per week, subject to manager approval and availability during core hours 10am-4pm. Requests should be submitted via the HR portal at least 1 day in advance.",
        "expected_sources": ["SMG Company Policy - Remote Work Clause 4.2"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["wfh", "remote work", "policy"],
    },
    {
        "question": "How do I submit expense claims?",
        "expected_answer": "Expense claims must be submitted within 14 days via the finance claims form with original receipt. Claims without receipts above RM50 will not be approved.",
        "expected_sources": ["SMG Company Policy - Expense Claims Clause 6.1"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["expenses", "claims", "finance"],
    },
    {
        "question": "How long is the probation period?",
        "expected_answer": "3 months, extendable once by up to 3 months at management's discretion.",
        "expected_sources": ["SMG Company Policy - Probation Clause 2.3"],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["probation", "employment"],
    },
    {
        "question": "If I've worked for 6 years, how many annual leave and sick leave days do I get in total?",
        "expected_answer": "16 days annual leave plus 22 days sick leave (not hospitalised), totaling 38 days. Up to 60 days sick leave if hospitalisation is needed.",
        "expected_sources": [
            "Employment Act 1955 (Malaysia) - Section 60E",
            "Employment Act 1955 (Malaysia) - Section 60F",
        ],
        "department": "hr",
        "lang": "en",
        "difficulty": "hard",
        "tags": ["leave", "multi-source", "reasoning"],
    },
    {
        "question": "What is the weather like today?",
        "expected_answer": "",
        "expected_sources": [],
        "department": "hr",
        "lang": "en",
        "difficulty": "easy",
        "tags": ["out-of-scope", "negative-test"],
    },
    {
        "question": "Can you tell me about the company's stock options?",
        "expected_answer": "",
        "expected_sources": [],
        "department": "hr",
        "lang": "en",
        "difficulty": "medium",
        "tags": ["out-of-scope", "negative-test"],
    },
    {
        "question": "Section 60E annual leave",
        "expected_answer": "8 days for less than 2 years, 12 days for 2-5 years, 16 days for 5+ years.",
        "expected_sources": ["Employment Act 1955 (Malaysia) - Section 60E"],
        "department": "hr",
        "lang": "en",
        "difficulty": "medium",
        "tags": ["exact-reference", "keyword-heavy"],
    },
]


def main():
    pool = get_pool()
    if pool is None:
        raise RuntimeError("Cloud SQL not configured.")

    with pool.connect() as conn:
        existing_questions = {
            row[0]
            for row in conn.execute(sql_text("SELECT question FROM eval_test_cases")).all()
        }

        inserted = 0
        for case in TEST_CASES:
            if case["question"] in existing_questions:
                print(f"skip (exists): {case['question'][:60]}")
                continue

            conn.execute(
                sql_text(
                    "INSERT INTO eval_test_cases "
                    "(question, expected_answer, expected_sources, department, lang, difficulty, tags) "
                    "VALUES (:question, :expected_answer, :expected_sources, :department, :lang, :difficulty, :tags)"
                ),
                {
                    "question": case["question"],
                    "expected_answer": case["expected_answer"],
                    "expected_sources": case["expected_sources"],
                    "department": case["department"],
                    "lang": case["lang"],
                    "difficulty": case["difficulty"],
                    "tags": case["tags"],
                },
            )
            conn.commit()
            print(f"added: {case['question'][:60]}")
            inserted += 1

    print(f"\nDone. Inserted {inserted} test case(s). Total: {len(existing_questions) + inserted}")


if __name__ == "__main__":
    main()
