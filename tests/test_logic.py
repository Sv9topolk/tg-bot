"""Чистая логика: перемешивание, подсчёт счёта, проценты, вердикты, валидация callback."""
from __future__ import annotations

import random

from bot.quiz import (
    QuizData,
    is_correct,
    percent,
    pick_verdict,
    shuffle_options,
    validate_answer,
    validate_next,
)


def test_shuffle_is_a_permutation(quiz: QuizData):
    q = quiz.questions[0]
    perm = shuffle_options(q, random.Random(42))
    assert sorted(perm) == list(range(len(q.options)))


def test_shuffle_depends_on_rng_seed(quiz: QuizData):
    q = quiz.questions[0]
    assert shuffle_options(q, random.Random(1)) == shuffle_options(q, random.Random(1))
    # с разными сидами полный порядок совпадает маловероятно; важна детерминированность


def test_score_changes_correctly_when_shuffled(quiz: QuizData):
    """Играем все 12 вопросов с перемешанными вариантами:
    выбор позиции с верным вариантом даёт +1, неверной — ничего."""
    rng = random.Random(7)
    score_right = score_wrong = 0
    for q in quiz.questions:
        perm = shuffle_options(q, rng)
        correct_pos = perm.index(q.correct_index)
        wrong_pos = next(p for p in range(len(perm)) if perm[p] != q.correct_index)
        score_right += int(is_correct(q, perm[correct_pos]))
        score_wrong += int(is_correct(q, perm[wrong_pos]))
    assert score_right == 12
    assert score_wrong == 0


def test_percent_rounds_to_nearest():
    # 12 вопросов: 0, 8.3→8, 16.7→17, 25, 33.3→33, 41.7→42, 50, 58.3→58, 66.7→67, 75, 83.3→83, 91.7→92, 100
    assert percent(0, 12) == 0
    assert percent(1, 12) == 8
    assert percent(2, 12) == 17
    assert percent(4, 12) == 33
    assert percent(8, 12) == 67
    assert percent(11, 12) == 92
    assert percent(12, 12) == 100


def test_verdict_matches_each_score(quiz: QuizData):
    """Вердикты привязаны к счёту 0..12: полоса данных = округлённый процент счёта."""
    for score in range(len(quiz.questions) + 1):
        assert pick_verdict(quiz, percent(score, 12)) == quiz.results[score].text


def test_verdict_selection_on_band_boundaries(quiz: QuizData):
    """Соседние счёта получают разные вердикты — все 13 полос живые."""
    verdicts = [pick_verdict(quiz, percent(s, 12)) for s in range(13)]
    assert len(set(verdicts)) == 13


def test_validate_answer_accepts_valid_and_rejects_stale(quiz: QuizData):
    assert validate_answer(quiz, 0, 0, 0)
    assert validate_answer(quiz, 7, 3, 7)    # 4-вариантный вопрос, последний вариант
    assert validate_answer(quiz, 11, 1, 11)  # последний вопрос (2 варианта), максимальный счёт
    assert not validate_answer(quiz, 12, 0, 0)   # устаревший: вопроса 12 нет
    assert not validate_answer(quiz, -1, 0, 0)
    assert not validate_answer(quiz, 0, 9, 0)    # варианта 9 нет
    assert not validate_answer(quiz, 0, 0, -1)
    assert not validate_answer(quiz, 5, 0, 6)    # счёт не может превышать число отвеченных


def test_validate_next_accepts_valid_and_rejects_stale(quiz: QuizData):
    assert validate_next(quiz, 0, 0)
    assert validate_next(quiz, 12, 12)  # переход к итогу после 12 вопросов
    assert not validate_next(quiz, 13, 0)
    assert not validate_next(quiz, -1, 0)
    assert not validate_next(quiz, 5, 6)
    assert not validate_next(quiz, 12, 13)
