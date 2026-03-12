import asyncio
import logging
from datetime import datetime

from aiogram import Bot, Dispatcher, types, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.types import ReplyKeyboardRemove

from config import BOT_TOKEN
from states import TrendSearch
from keyboards import (
    get_main_keyboard, get_period_keyboard,
    get_cancel_keyboard
)
from api_client import fetch_wordstat_data
from report_generator import (
    generate_excel_report, generate_chart,
    generate_text_report
)

# Настройка логирования
logging.basicConfig(level=logging.INFO)

# Инициализация бота и диспетчера
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


# --- Обработчики команд ---

@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Приветственное сообщение"""
    welcome_text = (
        "👋 *Добро пожаловать в бот для анализа трендов!*\n\n"
        "Я помогаю отслеживать популярность запросов через Яндекс.Wordstat.\n\n"
        "🔍 *Как это работает:*\n"
        "1. Нажмите кнопку «Найти тренд»\n"
        "2. Введите ключевое слово\n"
        "3. Выберите период анализа\n"
        "4. Получите отчёт с графиком и Excel-файлом\n\n"
        "Нажмите кнопку ниже, чтобы начать!"
    )
    await message.answer(
        welcome_text,
        parse_mode="Markdown",
        reply_markup=get_main_keyboard()
    )


@dp.message(F.text == "🔍 Найти тренд")
async def cmd_find_trend(message: types.Message, state: FSMContext):
    """Начало поиска тренда"""
    await state.set_state(TrendSearch.waiting_for_keyword)
    await message.answer(
        "Введите ключевое слово или фразу для анализа:",
        reply_markup=get_cancel_keyboard()
    )


@dp.message(F.text == "❌ Отменить")
async def cmd_cancel(message: types.Message, state: FSMContext):
    """Отмена текущего действия"""
    current_state = await state.get_state()
    if current_state is None:
        return

    await state.clear()
    await message.answer(
        "Действие отменено. Возвращайтесь, когда будете готовы!",
        reply_markup=get_main_keyboard()
    )


@dp.message(TrendSearch.waiting_for_keyword)
async def process_keyword(message: types.Message, state: FSMContext):
    """Обработка введённого ключевого слова"""
    keyword = message.text.strip()

    if len(keyword) < 2:
        await message.answer("Слишком короткое слово. Введите хотя бы 2 символа:")
        return

    await state.update_data(keyword=keyword)
    await state.set_state(TrendSearch.waiting_for_period_choice)

    await message.answer(
        f"Отлично! Анализируем слово *{keyword}*\n\n"
        f"Выберите период анализа:",
        parse_mode="Markdown",
        reply_markup=get_period_keyboard()
    )


# --- Обработчики выбора периода ---

@dp.callback_query(TrendSearch.waiting_for_period_choice, F.data.startswith("period_"))
async def process_period_choice(callback: types.CallbackQuery, state: FSMContext):
    """Обработка выбора периода (готового или своего)"""
    period = callback.data.replace("period_", "")

    if period == "custom":
        # Пользователь хочет ввести свой диапазон
        await state.set_state(TrendSearch.waiting_for_start_date)
        await callback.message.edit_text(
            "📅 Введите начальную дату в формате *ДД.ММ.ГГГГ*\n"
            "(например, 01.01.2026)\n\n"
            "Или нажмите ❌ Отменить",
            parse_mode="Markdown"
        )
        await callback.answer()
        return

    # Сохраняем выбранный период
    await state.update_data(period=period, is_custom=False)
    await callback.answer("Начинаю сбор данных...")

    # Запускаем процесс получения данных
    await fetch_and_send_report(callback.message, state)


@dp.message(TrendSearch.waiting_for_start_date)
async def process_start_date(message: types.Message, state: FSMContext):
    """Обработка ввода начальной даты"""
    date_text = message.text.strip()

    # Проверяем формат даты
    try:
        start_date = datetime.strptime(date_text, "%d.%m.%Y")
        # Проверяем, что дата не в будущем и не слишком старая
        if start_date > datetime.now():
            await message.answer("Дата не может быть в будущем. Введите корректную дату:")
            return

        # Сохраняем начальную дату
        await state.update_data(start_date=start_date.strftime("%Y-%m-%d"))
        await state.set_state(TrendSearch.waiting_for_end_date)

        await message.answer(
            f"Отлично! Теперь введите *конечную* дату в формате ДД.ММ.ГГГГ:",
            parse_mode="Markdown"
        )

    except ValueError:
        await message.answer(
            "❌ Неверный формат. Введите дату в формате *ДД.ММ.ГГГГ*\n"
            "(например, 01.01.2026)",
            parse_mode="Markdown"
        )


@dp.message(TrendSearch.waiting_for_end_date)
async def process_end_date(message: types.Message, state: FSMContext):
    """Обработка ввода конечной даты"""
    date_text = message.text.strip()
    data = await state.get_data()
    start_date_str = data.get("start_date")

    try:
        end_date = datetime.strptime(date_text, "%d.%m.%Y")
        start_date = datetime.strptime(start_date_str, "%Y-%m-%d")

        # Проверяем, что конечная дата не раньше начальной
        if end_date < start_date:
            await message.answer("❌ Конечная дата не может быть раньше начальной. Введите другую дату:")
            return

        # Проверяем, что период не слишком большой (например, не больше 5 лет)
        days_diff = (end_date - start_date).days
        if days_diff > 1825:  # 5 лет
            await message.answer("❌ Период не может превышать 5 лет. Введите меньший диапазон:")
            return

        # Сохраняем конечную дату
        await state.update_data(
            end_date=end_date.strftime("%Y-%m-%d"),
            period="custom",
            is_custom=True
        )

        await message.answer(
            f"📊 Анализируем период с *{start_date.strftime('%d.%m.%Y')}* "
            f"по *{end_date.strftime('%d.%m.%Y')}*\n"
            f"Начинаю сбор данных...",
            parse_mode="Markdown"
        )

        # Запускаем процесс получения данных
        await fetch_and_send_report(message, state)

    except ValueError:
        await message.answer(
            "❌ Неверный формат. Введите дату в формате *ДД.ММ.ГГГГ*",
            parse_mode="Markdown"
        )


# --- Основная функция получения и отправки отчёта ---

async def fetch_and_send_report(message: types.Message, state: FSMContext):
    """Получение данных и отправка отчёта пользователю"""
    data = await state.get_data()
    keyword = data.get("keyword")
    period = data.get("period")
    is_custom = data.get("is_custom", False)

    # Устанавливаем состояние обработки
    await state.set_state(TrendSearch.processing)

    # Отправляем сообщение о начале обработки
    processing_msg = await message.answer(
        "⏳ *Идёт сбор данных...*\n"
        "Это может занять несколько секунд",
        parse_mode="Markdown"
    )

    try:
        # Получаем данные из API (здесь будет реальный запрос к Яндекс.Wordstat)
        if is_custom:
            start_date = data.get("start_date")
            end_date = data.get("end_date")
            result_data = await fetch_wordstat_data(
                keyword, "custom",
                start_date=start_date,
                end_date=end_date
            )
        else:
            result_data = await fetch_wordstat_data(keyword, period)

        # Удаляем сообщение о процессе
        await processing_msg.delete()

        # Генерируем отчёты
        text_report = generate_text_report(result_data)
        excel_file = await generate_excel_report(result_data)
        chart_image = await generate_chart(result_data)

        # Отправляем результаты
        await message.answer(
            text_report,
            parse_mode="Markdown"
        )

        # Отправляем Excel-файл
        await message.answer_document(
            types.BufferedInputFile(
                excel_file.getvalue(),
                filename=f"trend_{keyword}_{period}.xlsx"
            ),
            caption="📊 Детальная статистика в Excel"
        )

        # Отправляем график
        await message.answer_photo(
            types.BufferedInputFile(
                chart_image.getvalue(),
                filename="chart.png"
            ),
            caption="📈 График динамики"
        )

        # Завершаем FSM и возвращаем главное меню
        await state.clear()
        await message.answer(
            "✅ Готово! Можете начать новый поиск.",
            reply_markup=get_main_keyboard()
        )

    except Exception as e:
        await processing_msg.delete()
        await message.answer(
            f"❌ *Ошибка при получении данных:*\n"
            f"`{str(e)}`\n\n"
            f"Попробуйте позже или выберите другой запрос.",
            parse_mode="Markdown",
            reply_markup=get_main_keyboard()
        )
        await state.clear()


# --- Запуск бота ---

async def main():
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())