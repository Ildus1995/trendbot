from aiogram import types
from aiogram.utils.keyboard import ReplyKeyboardBuilder, InlineKeyboardBuilder


def get_main_keyboard():
    """Главная клавиатура с кнопкой поиска"""
    builder = ReplyKeyboardBuilder()
    builder.add(types.KeyboardButton(text="🔍 Найти тренд"))
    return builder.as_markup(resize_keyboard=True)


def get_period_keyboard():
    """Инлайн-клавиатура с выбором периода + кнопка для своего диапазона"""
    builder = InlineKeyboardBuilder()

    periods = [
        ("Последний день", "period_day"),
        ("Последняя неделя", "period_week"),
        ("Последний месяц", "period_month"),
        ("Последний год", "period_year"),
        ("За всё время", "period_all"),
        ("📅 Свой диапазон", "period_custom")
    ]

    for text, callback in periods:
        builder.button(text=text, callback_data=callback)

    # Располагаем по 2 кнопки в ряд
    builder.adjust(2)
    return builder.as_markup()


def get_cancel_keyboard():
    """Клавиатура с кнопкой отмены"""
    builder = ReplyKeyboardBuilder()
    builder.add(types.KeyboardButton(text="❌ Отменить"))
    return builder.as_markup(resize_keyboard=True)