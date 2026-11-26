# Викторина по настольным играм — Telegram-бот

Telegram-бот-викторина из 12 вопросов о настольных играх (Python 3.12, aiogram 3.x).

Бот **stateless**: без БД, FSM-хранилищ и глобальных словарей. Весь прогресс прохождения
хранится в самих inline-кнопках (callback_data), поэтому перезапуск или «засыпание»
сервиса на Render Free не теряет прогресс игроков.

- Работает только в личных чатах; в группах на `/start` отвечает «Напишите мне в личные сообщения».
- Варианты перемешиваются при каждом показе, буквы А/Б/В/Г присваиваются после перемешивания.
- После ответа — ✅/❌, при ошибке правильный ответ, пояснение, кнопка «Далее ➡️» / «Узнать результат 🏁».
- В конце — «Правильных ответов: X из 12», вердикт с новогодним промокодом и «Пройти заново 🔄».

## Структура

```
bot/__main__.py      # точка входа: выбор режима polling | webhook
bot/config.py        # конфиг из env (BOT_TOKEN, BOT_MODE, WEBHOOK_SECRET, PORT, BASE_URL)
bot/quiz.py          # загрузка/валидация data/quiz.json + чистая логика (без aiogram)
bot/callbacks.py     # CallbackData-фабрики: a:<q>:<o>:<s>, n:<q>:<s>, s
bot/keyboards.py     # инлайн-клавиатуры
bot/handlers.py      # хендлеры Telegram
data/quiz.json       # вопросы, варианты, пояснения, вердикты
tests/               # pytest
scripts/check_quiz.py  # сверка quiz.json с исходным текстом Викторина.txt
```

## Локальный запуск (polling)

> ⚠️ **Не запускайте polling с продовым токеном.** При старте polling бот выполняет
> `delete_webhook` — webhook продового бота на Render сбросится, и он перестанет
> получать сообщения, пока webhook не установится заново при следующем старте сервиса.
> Локально используйте токен отдельного тестового бота.

PowerShell:
```powershell
py -3.12 -m venv .venv
.venv\Scripts\pip install -r requirements.txt
Copy-Item .env.example .env    # впишите в .env токен ТЕСТОВОГО бота, BOT_MODE=polling
.venv\Scripts\python -m pytest # тесты (валидация данных входит в них)
.venv\Scripts\python -m bot    # запуск
```

## Секрет для webhook

```powershell
.venv\Scripts\python -c "import secrets; print(secrets.token_hex(32))"
```

## Деплой на Render (Blueprint)

1. Загрузите код в репозиторий GitHub:
   ```powershell
   git push origin main
   ```
2. [Render Dashboard](https://dashboard.render.com) → **New +** → **Blueprint** →
   выберите репозиторий `Sv9topolk/tg-bot` → **Apply**.
   Render создаст web service по [render.yaml](render.yaml): plan free, runtime python,
   build `pip install -r requirements.txt`, start `python -m bot`, health check `/`.
3. При применении Blueprint Render запросит значения секретных переменных (`sync: false`):
   - `BOT_TOKEN` — токен **продового** бота от @BotFather;
   - `WEBHOOK_SECRET` — случайная строка, сгенерированная выше.
4. Дождитесь статуса **Live** (первый деплой ~2–5 минут).
5. Проверка webhook:
   - health check: откройте `https://<имя-сервиса>.onrender.com/` — должно вернуть `ok`;
   - `https://api.telegram.org/bot<BOT_TOKEN>/getWebhookInfo` — в ответе `url` должен быть
     `https://<имя-сервиса>.onrender.com/webhook`, поля `last_error_message`/`last_error_date`
     должны отсутствовать;
   - в Telegram: `/start` у продового бота → викторина.

### Альтернатива: ручное создание сервиса

Если Blueprint недоступен: **New +** → **Web Service** → подключите репозиторий и задайте:
- Runtime: Python;
- Build Command: `pip install -r requirements.txt`;
- Start Command: `python -m bot`;
- Health Check Path: `/`;
- Environment Variables: `BOT_TOKEN`, `WEBHOOK_SECRET`, `BOT_MODE=webhook`
  (`BASE_URL` не нужен — подставится из `RENDER_EXTERNAL_URL`).

## Render Free: сон и пробуждение

- Сервис засыпает после ~15 минут без входящих запросов. Первое сообщение после
  «пробуждения» может занять до минуты — это нормально.
- Прогресс викторины не теряется при перезапусках и засыпании: он хранится в callback_data.
- Каждый push в `main` запускает автодеплой: сервис перезапускается и заново ставит webhook.

## Изменение вопросов и вердиктов

Всё содержимое — в [data/quiz.json](data/quiz.json):

- `questions` — 12 вопросов: `text` (текст), `options` (2–4 варианта в исходном порядке),
  `correct_index` (индекс верного варианта в этом порядке), `explanation` (пояснение).
- `results` — 13 вердиктов, по одному на счёт 0–12. Полоса `min_percent/max_percent`
  соответствует округлённому проценту счёта: 0 → 0–7%, 1 → 8–16%, 2 → 17–24%, …,
  12 → 100%. Меняйте `text` нужной полосы — код трогать не нужно.

После правок запустите `pytest`: бот при старте валидирует данные (12 вопросов,
корректные индексы, покрытие вердиктами 0–100% без дыр и пересечений) и падает
с понятным сообщением при ошибке.

## Безопасность

- Токены и секреты живут только в переменных окружения (`BOT_TOKEN`, `WEBHOOK_SECRET`);
  в коде, логах и git их нет.
- `.env` в `.gitignore` и не коммитится; `.env.example` — шаблон без секретов.
- Webhook-запросы проверяются по заголовку `X-Telegram-Bot-Api-Secret-Token`
  (`SimpleRequestHandler` возвращает 403 на чужие запросы).
