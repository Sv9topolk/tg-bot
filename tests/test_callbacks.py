"""CallbackData: лимит 64 байта, упаковка/распаковка, невалидные данные без исключений."""
from __future__ import annotations

from bot.callbacks import AnswerCallback, NextCallback, StartCallback, try_unpack
from bot.keyboards import answer_keyboard, next_keyboard, restart_keyboard, start_keyboard
from bot.quiz import QuizData, validate_answer, validate_next


def test_start_callback_packs_to_single_byte():
    assert StartCallback().pack() == "s"
    assert len(StartCallback().pack().encode()) <= 64


def test_answer_callback_within_64_bytes_for_all_questions_and_options(quiz: QuizData):
    for q in range(len(quiz.questions)):
        for o in range(len(quiz.questions[q].options)):
            for s in range(q + 1):
                data = AnswerCallback(q=q, o=o, s=s).pack()
                assert len(data.encode()) <= 64, data


def test_next_callback_within_64_bytes_for_all_steps(quiz: QuizData):
    for q in range(len(quiz.questions) + 1):
        for s in range(q + 1):
            data = NextCallback(q=q, s=s).pack()
            assert len(data.encode()) <= 64, data


def test_keyboard_callback_data_within_64_bytes(quiz: QuizData):
    kb = answer_keyboard((2, 0, 3, 1), 11, 11)
    assert [btn.text for btn in kb.inline_keyboard[0]] == ["А", "Б", "В", "Г"]
    assert len(kb.inline_keyboard) == 1
    for btn in kb.inline_keyboard[0]:
        assert len(btn.callback_data.encode()) <= 64

    for btn in next_keyboard(12, 12, result=True).inline_keyboard[0]:
        assert len(btn.callback_data.encode()) <= 64
    for btn in next_keyboard(5, 3, result=False).inline_keyboard[0]:
        assert len(btn.callback_data.encode()) <= 64
    for kb in (restart_keyboard(), start_keyboard()):
        for btn in kb.inline_keyboard[0]:
            assert len(btn.callback_data.encode()) <= 64


def test_pack_unpack_roundtrip():
    cb = AnswerCallback(q=11, o=3, s=11)
    assert AnswerCallback.unpack(cb.pack()) == cb
    cb = NextCallback(q=12, s=12)
    assert NextCallback.unpack(cb.pack()) == cb
    assert StartCallback.unpack(StartCallback().pack()) == StartCallback()


def test_invalid_callback_data_does_not_raise():
    assert try_unpack(AnswerCallback, "a:garbage") is None
    assert try_unpack(AnswerCallback, "") is None
    assert try_unpack(AnswerCallback, "nonsense") is None
    assert try_unpack(AnswerCallback, "a:1:2") is None          # не хватает поля
    assert try_unpack(AnswerCallback, "a:x:y:z") is None        # не числа
    assert try_unpack(NextCallback, "a:1:2:3") is None          # чужой префикс
    assert try_unpack(StartCallback, "s:extra") is None         # лишнее поле


def test_stale_but_syntactically_valid_callback_rejected_by_validators(quiz: QuizData):
    """Старый callback с валидным форматом, но невалидными значениями: без исключений."""
    for q, o, s in [(99, 0, 0), (0, 99, 0), (0, 0, 99)]:
        cb = AnswerCallback(q=q, o=o, s=s)
        assert try_unpack(AnswerCallback, cb.pack()) == cb      # распаковка не падает
        assert not validate_answer(quiz, cb.q, cb.o, cb.s)      # хендлер отклонит
    for q, s in [(13, 0), (0, -1)]:
        cb = NextCallback(q=q, s=s)
        assert try_unpack(NextCallback, cb.pack()) == cb
        assert not validate_next(quiz, cb.q, cb.s)
