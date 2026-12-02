"""Данные data/quiz.json: валидация выполняется при загрузке (fixture в conftest)."""
from __future__ import annotations

from bot.quiz import DEFAULT_QUIZ_PATH, QuizData, image_path, pick_verdict


def test_quiz_file_exists():
    assert DEFAULT_QUIZ_PATH.is_file(), f"нет файла данных: {DEFAULT_QUIZ_PATH}"


def test_quiz_passes_validation_and_has_12_questions(quiz: QuizData):
    assert len(quiz.questions) == 12


def test_ids_are_sequential(quiz: QuizData):
    assert [q.id for q in quiz.questions] == list(range(1, 13))


def test_every_question_is_well_formed(quiz: QuizData):
    for q in quiz.questions:
        assert 2 <= len(q.options) <= 4
        assert 0 <= q.correct_index < len(q.options)
        assert q.text.strip()
        assert q.explanation.strip()
        assert all(o.strip() for o in q.options)


def test_results_cover_every_percent(quiz: QuizData):
    for pct in range(101):
        assert pick_verdict(quiz, pct)  # поднимет ошибку, если есть дыра в покрытии


def test_every_question_has_image(quiz: QuizData):
    for q in quiz.questions:
        assert image_path(q).is_file(), f"нет картинки для вопроса {q.id}: {image_path(q)}"
