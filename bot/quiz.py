"""Чистая логика викторины: загрузка/валидация данных, перемешивание, проверка,
подсчёт результата, выбор вердикта.

Модуль намеренно не зависит от aiogram — только stdlib, чтобы логику можно
было тестировать без Telegram.
"""
from __future__ import annotations

import json
import random
from dataclasses import dataclass
from pathlib import Path

DEFAULT_QUIZ_PATH = Path(__file__).resolve().parents[1] / "data" / "quiz.json"
ASSETS_DIR = Path(__file__).resolve().parents[1] / "assets"

EXPECTED_QUESTIONS = 12
MIN_OPTIONS = 2
MAX_OPTIONS = 4  # в сообщении варианты подписываются буквами А/Б/В/Г


class QuizDataError(RuntimeError):
    """Данные викторины отсутствуют, повреждены или не прошли валидацию."""


@dataclass(frozen=True)
class Question:
    id: int
    text: str
    options: tuple[str, ...]
    correct_index: int
    explanation: str


@dataclass(frozen=True)
class ResultBand:
    min_percent: int
    max_percent: int
    text: str


@dataclass(frozen=True)
class QuizData:
    questions: tuple[Question, ...]
    results: tuple[ResultBand, ...]


def image_path(question: Question) -> Path:
    """Картинка вопроса: assets/Вопрос_<id>.jpg (наличие проверяется при загрузке)."""
    return ASSETS_DIR / f"Вопрос_{question.id}.jpg"


def load_quiz(path: Path = DEFAULT_QUIZ_PATH) -> QuizData:
    """Загрузить и провалидировать данные. При ошибке — QuizDataError с понятным текстом."""
    path = Path(path)
    try:
        raw = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as e:
        raise QuizDataError(f"Файл данных викторины не найден: {path}") from e
    except (json.JSONDecodeError, UnicodeDecodeError) as e:
        raise QuizDataError(f"Файл данных викторины повреждён ({path}): {e}") from e
    quiz = _parse(raw, path)
    errors = _validate(quiz)
    if errors:
        raise QuizDataError(
            "Данные викторины не прошли валидацию:\n- " + "\n- ".join(errors)
        )
    return quiz


def _parse(raw: object, path: Path) -> QuizData:
    if not isinstance(raw, dict):
        raise QuizDataError(f"{path}: ожидается JSON-объект с секциями questions/results")
    try:
        raw_questions = raw["questions"]
        raw_results = raw["results"]
    except KeyError as e:
        raise QuizDataError(f"{path}: отсутствует секция {e}") from e
    if not isinstance(raw_questions, list) or not isinstance(raw_results, list):
        raise QuizDataError(f"{path}: секции questions/results должны быть списками")

    questions: list[Question] = []
    for i, item in enumerate(raw_questions, start=1):
        try:
            questions.append(
                Question(
                    id=int(item["id"]),
                    text=str(item["text"]),
                    options=tuple(str(o) for o in item["options"]),
                    correct_index=int(item["correct_index"]),
                    explanation=str(item["explanation"]),
                )
            )
        except (KeyError, TypeError, ValueError) as e:
            raise QuizDataError(f"{path}: вопрос №{i} повреждён: {e!r}") from e

    results: list[ResultBand] = []
    for i, item in enumerate(raw_results, start=1):
        try:
            results.append(
                ResultBand(
                    min_percent=int(item["min_percent"]),
                    max_percent=int(item["max_percent"]),
                    text=str(item["text"]),
                )
            )
        except (KeyError, TypeError, ValueError) as e:
            raise QuizDataError(f"{path}: вердикт №{i} повреждён: {e!r}") from e

    return QuizData(questions=tuple(questions), results=tuple(results))


def _validate(quiz: QuizData) -> list[str]:
    errors: list[str] = []

    if len(quiz.questions) != EXPECTED_QUESTIONS:
        errors.append(f"вопросов {len(quiz.questions)}, требуется ровно {EXPECTED_QUESTIONS}")
    if [q.id for q in quiz.questions] != list(range(1, len(quiz.questions) + 1)):
        errors.append("id вопросов должны идти подряд, начиная с 1")

    for q in quiz.questions:
        if not (MIN_OPTIONS <= len(q.options) <= MAX_OPTIONS):
            errors.append(
                f"вопрос {q.id}: {len(q.options)} вариантов, требуется {MIN_OPTIONS}–{MAX_OPTIONS}"
            )
        if not (0 <= q.correct_index < len(q.options)):
            errors.append(f"вопрос {q.id}: correct_index вне диапазона вариантов")
        if not q.text.strip():
            errors.append(f"вопрос {q.id}: пустой текст вопроса")
        if not q.explanation.strip():
            errors.append(f"вопрос {q.id}: пустое пояснение")
        if any(not o.strip() for o in q.options):
            errors.append(f"вопрос {q.id}: есть пустой вариант ответа")
        if not image_path(q).is_file():
            errors.append(f"вопрос {q.id}: нет файла картинки {image_path(q).name} в {ASSETS_DIR}")

    if not quiz.results:
        errors.append("секция results пуста")

    cursor = 0
    for band in sorted(quiz.results, key=lambda b: b.min_percent):
        if not (0 <= band.min_percent <= 100 and 0 <= band.max_percent <= 100):
            errors.append(
                f"вердикт {band.min_percent}–{band.max_percent}%: проценты вне диапазона 0–100"
            )
        elif band.min_percent > band.max_percent:
            errors.append(f"вердикт {band.min_percent}–{band.max_percent}%: min больше max")
        elif band.min_percent != cursor:
            errors.append(
                f"вердикты не покрывают проценты без дыр и пересечений (проблема у {cursor}%)"
            )
        cursor = max(cursor, band.max_percent + 1)
        if not band.text.strip():
            errors.append(f"вердикт {band.min_percent}–{band.max_percent}%: пустой текст")
    if cursor != 101:
        errors.append(f"вердикты покрывают проценты только до {cursor - 1}%, а не до 100")

    return errors


def shuffle_options(question: Question, rng: random.Random | None = None) -> tuple[int, ...]:
    """Случайный порядок показа вариантов: перестановка исходных индексов."""
    perm = list(range(len(question.options)))
    (rng if rng is not None else random).shuffle(perm)
    return tuple(perm)


def is_correct(question: Question, original_option_idx: int) -> bool:
    """Проверка ответа по ИСХОДНОМУ индексу варианта (до перемешивания)."""
    return original_option_idx == question.correct_index


def percent(score: int, total: int) -> int:
    """Доля верных ответов в процентах, с округлением до ближайшего целого."""
    if total <= 0:
        raise ValueError("total must be positive")
    return round(score * 100 / total)


def pick_verdict(quiz: QuizData, pct: int) -> str:
    """Текст-вердикт для доли верных ответов. Диапазоны проверены при загрузке."""
    for band in quiz.results:
        if band.min_percent <= pct <= band.max_percent:
            return band.text
    raise QuizDataError(f"Для {pct}% не найден вердикт (данные не прошли валидацию?)")


def validate_answer(quiz: QuizData, q_idx: int, option_idx: int, score_before: int) -> bool:
    """Валидный ответ из callback: индексы в диапазоне, счёт согласован с номером вопроса."""
    if not (0 <= q_idx < len(quiz.questions)):
        return False
    if not (0 <= option_idx < len(quiz.questions[q_idx].options)):
        return False
    return 0 <= score_before <= q_idx


def validate_next(quiz: QuizData, next_idx: int, score: int) -> bool:
    """Валидный переход из callback: 0..12; счёт не может превышать число отвеченных."""
    if not (0 <= next_idx <= len(quiz.questions)):
        return False
    return 0 <= score <= next_idx
