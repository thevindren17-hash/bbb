"""Terminal chat mode for testing the RAG engine locally.

Usage:
  python chat.py                    # general department
  python chat.py --department hr    # specific department
"""

import argparse
import time

from dotenv import load_dotenv

load_dotenv()

from answer_engine import get_answer


def main():
    parser = argparse.ArgumentParser(description="Chat with the Knowledge Assistant")
    parser.add_argument("--department", type=str, default="general", help="Department to query")
    args = parser.parse_args()

    print("=" * 60)
    print("  Knowledge Assistant — Terminal Mode")
    print(f"  Department: {args.department}")
    print("  Type your question and press Enter. Type 'quit' to exit.")
    print("=" * 60)
    print()

    while True:
        try:
            query = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\nBye.")
            break

        if not query:
            continue
        if query.lower() in ("quit", "exit", "q"):
            print("Bye.")
            break

        start = time.time()
        result = get_answer(query=query, department=args.department)
        elapsed = time.time() - start

        print(f"\nBot: {result['answer']}")
        if result.get("sources"):
            print(f"\n  Sources: {', '.join(result['sources'])}")
        print(f"  [{result['generated_by']}] {elapsed:.1f}s")
        print()


if __name__ == "__main__":
    main()
