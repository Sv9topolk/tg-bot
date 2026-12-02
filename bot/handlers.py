"""Хендлеры Telegram: /start, показ вопросов, обработка ответов, итог.

Все тексты из data/quiz.json экранируются html.escape (parse_mode=HTML задан
по умолчанию в Bot). Бот работает только в личных чатах.
"""
from __future__ import annotations

import html
import logging
import re
from typing import Optional

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.filters import Command
from aiogram.types import CallbackQuery, FSInputFile, InaccessibleMessage, Message

from bot.callbacks import AnswerCallback, NextCallback, StartCallback, try_unpack
from bot.keyboards import (
    LETTERS,
    answer_keyboard,
    next_keyboard,
    restart_keyboard,
    start_keyboard,
)
from bot.quiz import (
    QuizData,
    image_path,
    is_correct,
    percent,
    pick_verdict,
    shuffle_options,
    validate_answer,
    validate_next,
)

router = Router()
logger = logging.getLogger(__name__)

GROUP_NOTICE = "Напишите мне в личные сообщения"
STALE_NOTICE = "Начните заново: /start"

GREETING = (
    "🎲 <b>Викторина по настольным играм</b>\n\n"
    "Привет! Вас ждут 12 вопросов — о механиках, истории и премиях настольных игр. "
    "Варианты каждый раз перемешиваются заново, так что рассчитывать можно только "
    "на свои знания.\n\nГотовы? Жмите «Начать»!"
)


def esc(text: str) -> str:
    return html.escape(text, quote=True)


def _usable_private_message(cb: CallbackQuery) -> Optional[Message]:
    """Сообщение с кнопкой доступно для редактирования и находится в личном чате."""
    message = cb.message
    if message is None or isinstance(message, InaccessibleMessage):
        return None
    if message.chat.type != "private":
        return None
    return message


def question_view(
    quiz: QuizData, question_idx: int, score_before: int
) -> tuple[str, tuple[int, ...]]:
    """Текст вопроса с перемешанными вариантами (буквы присваиваются после перемешивания)."""
    q = quiz.questions[question_idx]
    perm = shuffle_options(q)
    options = "\n".join(
        f"{letter}) {esc(q.options[original_idx])}"
        for letter, original_idx in zip(LETTERS, perm)
    )
    text = (
        f"❓ <b>Вопрос {question_idx + 1} из {len(quiz.questions)}</b>\n\n"
        f"{esc(q.text)}\n\n"
        f"{options}"
    )
    return text, perm


def answer_view(
    quiz: QuizData, question_idx: int, chosen_original_idx: int, correct: bool
) -> str:
    q = quiz.questions[question_idx]
    lines = [
        f"❓ <b>Вопрос {question_idx + 1} из {len(quiz.questions)}</b>",
        "",
        esc(q.text),
        "",
        f"Ваш ответ: {esc(q.options[chosen_original_idx])} {'✅' if correct else '❌'}",
    ]
    if not correct:
        lines.append(f"Правильный ответ: {esc(q.options[q.correct_index])}")
    lines += ["", esc(q.explanation)]
    return "\n".join(lines)


def result_view(quiz: QuizData, score: int) -> str:
    total = len(quiz.questions)
    pct = percent(score, total)
    # **текст** в вердиктах → полужирный (после html.escape звёздочки не тронуты)
    verdict = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", esc(pick_verdict(quiz, pct)))
    return (
        f"🏁 <b>Правильных ответов: {score} из {total}</b>\n\n"
        f"{verdict}"
    )


async def _remove_keyboard(message: Message) -> None:
    try:
        await message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest as e:
        logger.warning("edit_reply_markup не выполнен: %s", e.message)


async def _send_question(message: Message, quiz: QuizData, idx: int, score: int) -> None:
    text, perm = question_view(quiz, idx, score)
    await message.answer_photo(
        FSInputFile(image_path(quiz.questions[idx])),
        caption=text,
        reply_markup=answer_keyboard(perm, idx, score),
    )


# --- /start ------------------------------------------------------------


@router.message(Command("start"), F.chat.type == "private")
async def cmd_start_private(message: Message) -> None:
    await message.answer(GREETING, reply_markup=start_keyboard())


@router.message(Command("start"))
async def cmd_start_elsewhere(message: Message) -> None:
    await message.answer(GROUP_NOTICE)


# --- callback «s»: старт / рестарт -------------------------------------


@router.callback_query(StartCallback.filter())
async def on_quiz_start(cb: CallbackQuery, quiz: QuizData) -> None:
    message = _usable_private_message(cb)
    if message is None:
        await cb.answer(GROUP_NOTICE)
        return
    await cb.answer()
    await _remove_keyboard(message)
    await _send_question(message, quiz, 0, score=0)


# --- callback «a:q:o:s»: ответ на вопрос -------------------------------


@router.callback_query(AnswerCallback.filter())
async def on_answer(cb: CallbackQuery, callback_data: AnswerCallback, quiz: QuizData) -> None:
    message = _usable_private_message(cb)
    q, o, s = callback_data.q, callback_data.o, callback_data.s
    if message is None or not validate_answer(quiz, q, o, s):
        await cb.answer(STALE_NOTICE)
        return
    # Снимаем кнопки с вопроса-фото. Повторное нажатие кнопки уже отвеченного
    # вопроса даст «message is not modified» — выходим без дубля ответа.
    try:
        await message.edit_reply_markup(reply_markup=None)
    except TelegramBadRequest as e:
        if "message is not modified" in e.message:
            await cb.answer()
            return
        logger.warning("edit_reply_markup не выполнен: %s", e.message)
    await cb.answer()
    correct = is_correct(quiz.questions[q], o)
    new_score = s + int(correct)
    text = answer_view(quiz, q, o, correct)
    last_answered = q + 1 == len(quiz.questions)
    await message.answer(text, reply_markup=next_keyboard(q + 1, new_score, result=last_answered))


# --- callback «n:q:s»: далее / к итогу ---------------------------------


@router.callback_query(NextCallback.filter())
async def on_next(cb: CallbackQuery, callback_data: NextCallback, quiz: QuizData) -> None:
    message = _usable_private_message(cb)
    q, s = callback_data.q, callback_data.s
    if message is None or not validate_next(quiz, q, s):
        await cb.answer(STALE_NOTICE)
        return
    await cb.answer()
    await _remove_keyboard(message)
    if q < len(quiz.questions):
        await _send_question(message, quiz, q, score=s)
    else:
        await message.answer(result_view(quiz, s), reply_markup=restart_keyboard())


# --- всё остальное: невалидные/устаревшие callback ---------------------


@router.callback_query()
async def on_unknown_callback(cb: CallbackQuery) -> None:
    """Ни один фильтр не совпал: мусор в callback_data или чужой формат."""
    logger.info("Невалидный callback_data: %r", cb.data)
    await cb.answer(STALE_NOTICE)
