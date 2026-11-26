"""Точка входа: python -m bot. Режим выбирается по BOT_MODE (polling|webhook).

polling — локальная разработка (тестовый бот).
webhook — прод на Render Free: aiohttp-сервер на 0.0.0.0:$PORT, путь /webhook,
          проверка secret_token, set_webhook при старте, GET / → 200 «ok».
"""
from __future__ import annotations

import asyncio
import logging
import sys

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application
from pydantic import ValidationError

from bot.config import Settings
from bot.handlers import router
from bot.quiz import DEFAULT_QUIZ_PATH, QuizDataError, load_quiz

WEBHOOK_PATH = "/webhook"
logger = logging.getLogger(__name__)


async def health_check(_: web.Request) -> web.Response:
    """GET / — для health check Render."""
    return web.Response(text="ok")


async def run_polling(bot: Bot, dp: Dispatcher) -> None:
    await bot.delete_webhook(drop_pending_updates=True)
    await dp.start_polling(bot)


def _make_set_webhook_hook(settings: Settings, dp: Dispatcher):
    async def on_startup(bot: Bot) -> None:
        url = settings.base_url.rstrip("/") + WEBHOOK_PATH
        await bot.set_webhook(
            url,
            secret_token=settings.webhook_secret,
            drop_pending_updates=True,
            allowed_updates=dp.resolve_used_update_types(),
        )
        logger.info("Webhook установлен: %s", url)

    return on_startup


def run_webhook(bot: Bot, dp: Dispatcher, settings: Settings) -> None:
    app = web.Application()
    app.router.add_get("/", health_check)
    SimpleRequestHandler(
        dispatcher=dp,
        bot=bot,
        secret_token=settings.webhook_secret,
    ).register(app, path=WEBHOOK_PATH)
    setup_application(app, dp, bot=bot)
    dp.startup.register(_make_set_webhook_hook(settings, dp))
    web.run_app(app, host="0.0.0.0", port=settings.port)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    try:
        settings = Settings()
    except ValidationError as e:
        sys.exit(
            "Конфигурация бота задана не полностью (проверьте .env / переменные окружения):\n"
            f"{e}"
        )
    try:
        quiz = load_quiz(DEFAULT_QUIZ_PATH)
    except QuizDataError as e:
        sys.exit(str(e))
    logger.info("Викторина загружена: %d вопросов", len(quiz.questions))

    bot = Bot(token=settings.bot_token, default=DefaultBotProperties(parse_mode="HTML"))
    dp = Dispatcher()
    dp.include_router(router)
    dp["quiz"] = quiz

    if settings.bot_mode == "polling":
        asyncio.run(run_polling(bot, dp))
        return

    if not settings.base_url:
        sys.exit(
            "BOT_MODE=webhook требует BASE_URL "
            "(на Render задаётся автоматически через RENDER_EXTERNAL_URL)."
        )
    if not settings.webhook_secret:
        sys.exit(
            "BOT_MODE=webhook требует WEBHOOK_SECRET — случайную строку "
            '(сгенерировать: python -c "import secrets; print(secrets.token_hex(32))").'
        )
    run_webhook(bot, dp, settings)


if __name__ == "__main__":
    main()
