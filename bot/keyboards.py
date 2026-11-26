"""Инлайн-клавиатуры викторины."""
from __future__ import annotations

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from bot.callbacks import AnswerCallback, NextCallback, StartCallback, pack_callback

LETTERS = ("А", "Б", "В", "Г")

BTN_START = "Начать"
BTN_NEXT = "Далее ➡️"
BTN_RESULT = "Узнать результат 🏁"
BTN_RESTART = "Пройти заново 🔄"


def _one_row(buttons: list[InlineKeyboardButton]) -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[buttons])


def start_keyboard() -> InlineKeyboardMarkup:
    return _one_row(
        [InlineKeyboardButton(text=BTN_START, callback_data=pack_callback(StartCallback()))]
    )


def restart_keyboard() -> InlineKeyboardMarkup:
    return _one_row(
        [InlineKeyboardButton(text=BTN_RESTART, callback_data=pack_callback(StartCallback()))]
    )


def answer_keyboard(
    display_perm: tuple[int, ...], question_idx: int, score_before: int
) -> InlineKeyboardMarkup:
    """Кнопки-буквы в один ряд. display_perm[p] — исходный индекс варианта на позиции p."""
    buttons = [
        InlineKeyboardButton(
            text=LETTERS[pos],
            callback_data=pack_callback(
                AnswerCallback(q=question_idx, o=original_idx, s=score_before)
            ),
        )
        for pos, original_idx in enumerate(display_perm)
    ]
    return _one_row(buttons)


def next_keyboard(next_idx: int, score: int, *, result: bool) -> InlineKeyboardMarkup:
    """«Далее ➡️», а после последнего вопроса — «Узнать результат 🏁»."""
    label = BTN_RESULT if result else BTN_NEXT
    return _one_row(
        [
            InlineKeyboardButton(
                text=label, callback_data=pack_callback(NextCallback(q=next_idx, s=score))
            )
        ]
    )
