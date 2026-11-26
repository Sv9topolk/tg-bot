"""One-time check: quiz.json vs Викторина.txt.

Verifies:
  1. Encoding of the source file (utf-8 -> cp1251 fallback).
  2. Schema: 12 questions, >=2 options each, correct_index in range,
     non-empty explanation, results bands cover 0..100 with no gaps/overlaps.
  3. Verbatim transfer: every question text, option and explanation must be
     found in the source (whitespace-normalized), with only the explicitly
     allowed edits applied to the source before comparison.
  4. Telegram message length: worst-case question and answer messages < 4096.

Run:  .venv/Scripts/python.exe -I scripts/check_quiz.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "Викторина.txt"
DATA = ROOT / "data" / "quiz.json"

TOTAL = 12
LETTERS = ["А", "Б", "В", "Г"]


def detect_encoding(path: Path) -> str:
    raw = path.read_bytes()
    for enc in ("utf-8-sig", "cp1251"):
        try:
            raw.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    raise SystemExit("Cannot detect encoding (utf-8/cp1251)")


def norm(s: str) -> str:
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    errors: list[str] = []

    enc = detect_encoding(SRC)
    print(f"[1] Source encoding: {enc}")
    src = norm(SRC.read_text(encoding=enc))

    # Allowed edits from the spec, applied to the source before comparison.
    editable = src
    editable = editable.replace("построениек", "построение")            # Q3 typo
    editable = editable.replace(                                        # Q7 hidden answer
        "Ответ: это игра, которая", "Ответ: Пуэрто-Рико — это игра, которая"
    )
    editable = editable.replace("s d'Or:", "As d'Or:")                  # Q8 award name
    editable = editable.replace(                                        # Q8 phrase removal
        "Подробнее у меня расписано по каждому варианту. Сюда не прописываю.", ""
    )
    editable = editable.replace(                                        # Q8 phrase removal (per user)
        "У остальных игр награды не во всех премиях.", ""
    )
    editable = editable.replace("Ответ: ", "")                          # Q1-12: drop answer lines

    data = json.loads(DATA.read_text(encoding="utf-8"))
    questions = data["questions"]
    results = data["results"]

    # --- schema ---
    if len(questions) != TOTAL:
        errors.append(f"got {len(questions)} questions, expected {TOTAL}")
    ids = [q["id"] for q in questions]
    if ids != list(range(1, TOTAL + 1)):
        errors.append(f"ids not in order 1..12: {ids}")

    for q in questions:
        tag = f"Q{q['id']}"
        if len(q["options"]) < 2:
            errors.append(f"{tag}: {len(q['options'])} options (<2)")
        if not (0 <= q["correct_index"] < len(q["options"])):
            errors.append(f"{tag}: correct_index {q['correct_index']} out of range")
        if not norm(q["explanation"]):
            errors.append(f"{tag}: empty explanation")
        if len(q["options"]) > len(LETTERS):
            errors.append(f"{tag}: more options than letters A..G")

    bands = sorted(results, key=lambda r: r["min_percent"])
    cursor = 0
    for r in bands:
        if r["min_percent"] != cursor:
            errors.append(f"results: gap/overlap at {cursor}..{r['min_percent']}")
        cursor = r["max_percent"] + 1
    if cursor != 101:
        errors.append(f"results: coverage ends at {cursor - 1}, not 100")

    # --- verbatim transfer ---
    for q in questions:
        tag = f"Q{q['id']}"
        if norm(q["text"]) not in editable:
            errors.append(f"{tag}: question text not found verbatim in source")
        for opt in q["options"]:
            if norm(opt) not in editable:
                errors.append(f"{tag}: option '{opt}' not found verbatim in source")
        if norm(q["explanation"]) not in editable:
            errors.append(f"{tag}: explanation not found verbatim in source")

    # --- message length limits ---
    def question_len(i: int) -> int:
        q = questions[i]
        opts = "\n".join(f"{LETTERS[k]}) {o}" for k, o in enumerate(q["options"]))
        return len(f"Вопрос {i + 1} из {TOTAL}\n\n{q['text']}\n\n{opts}")

    def answer_len(i: int) -> int:
        q = questions[i]
        n = i + 1
        marked = "\n".join(f"{LETTERS[k]}) {o}" for k, o in enumerate(q["options"]))
        wrong_case = (
            f"Вопрос {n} из {TOTAL}\n\n{q['text']}\n\n{marked}\n\n"
            f"❌ Неверно.\nПравильный ответ: {q['options'][q['correct_index']]}\n\n"
            f"{q['explanation']}"
        )
        return len(wrong_case)

    max_q = max(question_len(i) for i in range(len(questions)))
    max_a = max(answer_len(i) for i in range(len(questions)))
    worst_q = max(range(len(questions)), key=question_len)
    worst_a = max(range(len(questions)), key=answer_len)
    print(f"[4] Max question message: {max_q} chars (Q{worst_q + 1})")
    print(f"[4] Max answer message:   {max_a} chars (Q{worst_a + 1})")
    if max(max_q, max_a) >= 4096:
        errors.append("message longer than 4096 chars")

    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nOK: schema, verbatim transfer and length limits.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
