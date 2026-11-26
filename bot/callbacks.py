"""CallbackData-фабрики aiogram 3: всё состояние прохождения живёт в callback_data,
бот stateless (без БД/FSM/глобальных словарей) и переживает перезапуск сервиса.

Форматы (лимит callback_data — 64 байта, значения тут всегда однозначные):
  a:<question_idx>:<original_option_idx>:<score_before>  — ответ на вопрос
  n:<next_question_idx>:<score>                          — «Далее» (next_idx == 12 → итог)
  s                                                      — старт / рестарт викторины
"""
from __future__ import annotations

from typing import Any, Optional, Type, TypeVar

from aiogram.filters.callback_data import CallbackData

T = TypeVar("T", bound=CallbackData)


class AnswerCallback(CallbackData, prefix="a"):
    q: int  # индекс вопроса (0..11)
    o: int  # индекс выбранного варианта В ИСХОДНОМ порядке (до перемешивания)
    s: int  # счёт до ответа на этот вопрос


class NextCallback(CallbackData, prefix="n"):
    q: int  # индекс следующего вопроса (0..11) или 12 — показать итог
    s: int  # текущий счёт


class StartCallback(CallbackData, prefix="s"):
    """Старт/рестарт — без полей, упаковывается просто в `s`."""


def try_unpack(cls: Type[T], data: str) -> Optional[T]:
    """Безопасная распаковка: невалидная/чужая строка -> None вместо исключения."""
    try:
        return cls.unpack(data)
    except Exception:  # noqa: BLE001 — любой мусор в callback_data не должен ронять бота
        return None


def pack_callback(callback: Any) -> str:
    """pack() с проверкой лимита 64 байта (aiogram проверяет сам, тут то же правило)."""
    data = callback.pack()
    if len(data.encode()) > 64:
        raise ValueError(f"callback_data длиннее 64 байт: {data!r}")
    return data
