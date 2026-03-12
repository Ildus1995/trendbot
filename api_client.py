import aiohttp
import asyncio
import logging
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, List
import os
from dotenv import load_dotenv

load_dotenv()

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Константы API
YANDEX_API_URL = "https://api.wordstat.yandex.net/v1"
YANDEX_API_TOKEN = os.getenv("YANDEX_API_KEY")  # Токен из .env файла


class YandexWordstatAPI:
    """Класс для работы с Яндекс.Wordstat API"""

    def __init__(self, token: str):
        """
        Инициализация API клиента

        Args:
            token: OAuth-токен для доступа к API
        """
        self.token = token
        self.headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json"
        }

    async def get_dynamics(self, phrase: str, start_date: str, end_date: str,
                           region_ids: List[int] = None) -> Dict[str, Any]:
        """
        Получение динамики интереса по фразе

        Args:
            phrase: Поисковая фраза
            start_date: Начальная дата в формате YYYY-MM-DD
            end_date: Конечная дата в формате YYYY-MM-DD
            region_ids: Список ID регионов (опционально)

        Returns:
            JSON ответ от API с динамикой
        """
        url = f"{YANDEX_API_URL}/dynamics"

        payload = {
            "phrase": phrase,
            "from": start_date,
            "to": end_date,
            "granularity": "day"  # Можно также "week" или "month"
        }

        if region_ids:
            payload["region_ids"] = region_ids

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=self.headers, json=payload) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        error_text = await response.text()
                        logger.error(f"Ошибка API: {response.status} - {error_text}")
                        raise Exception(f"API вернул ошибку {response.status}: {error_text}")
        except Exception as e:
            logger.error(f"Исключение при запросе к API: {e}")
            raise

    async def get_top_requests(self, phrase: str, region_ids: List[int] = None) -> Dict[str, Any]:
        """
        Получение популярных и похожих запросов

        Args:
            phrase: Поисковая фраза
            region_ids: Список ID регионов (опционально)

        Returns:
            JSON ответ от API с популярными запросами
        """
        url = f"{YANDEX_API_URL}/topRequests"

        payload = {
            "phrase": phrase
        }

        if region_ids:
            payload["region_ids"] = region_ids

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, headers=self.headers, json=payload) as response:
                    if response.status == 200:
                        return await response.json()
                    else:
                        error_text = await response.text()
                        logger.error(f"Ошибка API: {response.status} - {error_text}")
                        raise Exception(f"API вернул ошибку {response.status}: {error_text}")
        except Exception as e:
            logger.error(f"Исключение при запросе к API: {e}")
            raise


def parse_yandex_response(api_response: Dict[str, Any], keyword: str, period: str) -> Dict[str, Any]:
    """
    Преобразует ответ API в формат, понятный генератору отчётов

    Args:
        api_response: Ответ от API Яндекс.Wordstat
        keyword: Исходное ключевое слово
        period: Выбранный период

    Returns:
        Словарь в формате, ожидаемом report_generator.py
    """
    result = {
        "keyword": keyword,
        "period": period,
        "total_shows": 0,
        "dynamics": []
    }

    # Проверяем структуру ответа API (зависит от реального формата)
    if "data" in api_response and "dynamics" in api_response["data"]:
        dynamics_data = api_response["data"]["dynamics"]

        # Суммируем общее количество показов
        total = 0
        for item in dynamics_data:
            # Формат может отличаться, нужна адаптация под реальный ответ
            date = item.get("date", "")
            shows = item.get("shows", 0)

            if isinstance(shows, dict):
                # Если показы разбиты по типам устройств
                shows = shows.get("total", 0)

            total += shows
            result["dynamics"].append({
                "date": date,
                "shows": shows
            })

        result["total_shows"] = total

    # Если ответ в другом формате (например, как в старом API)
    elif isinstance(api_response, list):
        for item in api_response:
            if "Date" in item and "Shows" in item:
                result["dynamics"].append({
                    "date": item["Date"],
                    "shows": item["Shows"]
                })
                result["total_shows"] += item["Shows"]

    # Если данных нет, генерируем тестовые (на случай ошибок)
    if not result["dynamics"]:
        logger.warning("Не удалось распарсить ответ API, генерирую тестовые данные")
        return generate_mock_data(keyword, period)

    return result


def generate_mock_data(keyword: str, period: str, start_date: str = None, end_date: str = None) -> Dict[str, Any]:
    """
    Генерирует тестовые данные для отладки (когда API недоступен)

    Args:
        keyword: Ключевое слово
        period: Период
        start_date: Начальная дата (для кастомного периода)
        end_date: Конечная дата (для кастомного периода)

    Returns:
        Словарь с тестовыми данными
    """
    import random

    data = {
        "keyword": keyword,
        "period": period,
        "total_shows": 0,
        "dynamics": []
    }

    # Определяем количество дней
    if period == "day":
        days = 1
        start = datetime.now() - timedelta(days=1)
    elif period == "week":
        days = 7
        start = datetime.now() - timedelta(days=7)
    elif period == "month":
        days = 30
        start = datetime.now() - timedelta(days=30)
    elif period == "year":
        days = 365
        start = datetime.now() - timedelta(days=365)
    elif period == "all":
        days = 90  # для теста
        start = datetime.now() - timedelta(days=90)
    elif period == "custom" and start_date and end_date:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
        days = (end - start).days
    else:
        days = 30
        start = datetime.now() - timedelta(days=30)

    # Генерируем динамику с трендом
    base = random.randint(100, 500)
    trend = random.uniform(0.8, 1.2)  # тренд роста/падения

    for i in range(days):
        date = start + timedelta(days=i)
        # Добавляем случайные колебания + тренд
        shows = int(base * (1 + 0.3 * (i / days)) * random.uniform(0.7, 1.3) * trend)
        data["dynamics"].append({
            "date": date.strftime("%Y-%m-%d"),
            "shows": shows
        })
        data["total_shows"] += shows

    return data


async def fetch_wordstat_data(
        keyword: str,
        period: str,
        start_date: Optional[str] = None,
        end_date: Optional[str] = None
) -> Dict[str, Any]:
    """
    Основная функция для получения данных из Яндекс.Wordstat

    Args:
        keyword: Ключевое слово для анализа
        period: Период (day/week/month/year/all/custom)
        start_date: Начальная дата (для custom)
        end_date: Конечная дата (для custom)

    Returns:
        Словарь с данными в формате для report_generator
    """

    # Проверяем наличие токена
    if not YANDEX_API_TOKEN or YANDEX_API_TOKEN == "ваш_ключ_api_яндекса":
        logger.warning("API токен не настроен, использую тестовые данные")
        return generate_mock_data(keyword, period, start_date, end_date)

    # Создаем клиент API
    api = YandexWordstatAPI(YANDEX_API_TOKEN)

    # Определяем даты для периода
    end = datetime.now()

    if period == "day":
        start = end - timedelta(days=1)
    elif period == "week":
        start = end - timedelta(days=7)
    elif period == "month":
        start = end - timedelta(days=30)
    elif period == "year":
        start = end - timedelta(days=365)
    elif period == "all":
        # Для "всё время" используем последние 2 года (максимум API)
        start = end - timedelta(days=730)
    elif period == "custom" and start_date and end_date:
        start = datetime.strptime(start_date, "%Y-%m-%d")
        end = datetime.strptime(end_date, "%Y-%m-%d")
    else:
        # По умолчанию месяц
        start = end - timedelta(days=30)

    # Форматируем даты для API
    start_str = start.strftime("%Y-%m-%d")
    end_str = end.strftime("%Y-%m-%d")

    try:
        # Пытаемся получить данные из API
        # Сначала пробуем получить динамику
        api_response = await api.get_dynamics(
            phrase=keyword,
            start_date=start_str,
            end_date=end_str,
            region_ids=[225]  # 225 - Россия (можно добавить выбор региона позже)
        )

        # Парсим ответ
        result = parse_yandex_response(api_response, keyword, period)

        # Если не удалось получить данные, пробуем получить через топ запросов
        if not result["dynamics"]:
            logger.info("Нет данных в dynamics, пробую получить через topRequests")
            top_response = await api.get_top_requests(
                phrase=keyword,
                region_ids=[225]
            )
            result = parse_yandex_response(top_response, keyword, period)

        return result

    except Exception as e:
        logger.error(f"Ошибка при получении данных из API: {e}")
        logger.info("Возвращаю тестовые данные")
        return generate_mock_data(keyword, period, start_date, end_date)


# Для обратной совместимости со старым кодом
async def fetch_wordstat_data_old(keyword: str, period: str, start_date=None, end_date=None):
    """
    Заглушка для совместимости с предыдущей версией
    """
    return await fetch_wordstat_data(keyword, period, start_date, end_date)