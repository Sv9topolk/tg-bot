import pytest

from bot.quiz import QuizData, load_quiz


@pytest.fixture(scope="session")
def quiz() -> QuizData:
    return load_quiz()  # не прошел бы валидацию — тесты бы упали
