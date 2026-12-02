"""One-time check: quiz.json vs Викторина.txt.

Verifies:
  1. Encoding of the source file (utf-8 -> cp1251 fallback).
  2. Schema: 12 questions, >=2 options each, correct_index in range,
     non-empty explanation, results bands cover 0..100 with no gaps/overlaps.
  3. Verbatim transfer: every question text, option and explanation must be
     found in the source (whitespace-normalized), with only the explicitly
     allowed edits applied to the source before comparison.
  4. Telegram message length: question caption < 1024, answer message < 4096.
  5. Per-question image files exist in assets/ (Вопрос_<id>.jpg).
  6. Final promo block: every result verdict contains the source text after
     the «ВАЖНО» marker; '**' bold markers are balanced.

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
    editable = editable.replace(                                        # Q3 missing opening quote
        "Орлеан» сделал", "«Орлеан» сделал"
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

    # --- final promo block vs the source text after the «ВАЖНО» marker ---
    marker = src.find("ВАЖНО")
    if marker == -1:
        errors.append("source: no 'ВАЖНО' final-block marker")
    else:
        colon = src.find(":", marker)
        final_block = norm(src[colon + 1 :]) if colon != -1 else ""
        if not final_block:
            errors.append("source: empty final block after 'ВАЖНО'")
        for i, r in enumerate(results):
            if r["text"].count("**") % 2 != 0:
                errors.append(f"results[{i}]: unbalanced '**' bold markers")
            if final_block and final_block not in norm(r["text"].replace("**", "")):
                errors.append(f"results[{i}]: final promo block missing or outdated")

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
    print(f"[4] Max question caption: {max_q} chars (Q{worst_q + 1})")
    print(f"[4] Max answer message:   {max_a} chars (Q{worst_a + 1})")
    if max_q >= 1024:
        errors.append(f"question caption longer than 1024 chars ({max_q})")
    if max_a >= 4096:
        errors.append(f"answer message longer than 4096 chars ({max_a})")

    # --- images ---
    for q in questions:
        img = ROOT / "assets" / f"Вопрос_{q['id']}.jpg"
        if not img.is_file():
            errors.append(f"Q{q['id']}: нет картинки {img.name}")

    if errors:
        print("\nERRORS:")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nOK: schema, verbatim transfer, length limits and images.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
