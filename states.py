from aiogram.fsm.state import State, StatesGroup

class TrendSearch(StatesGroup):
    waiting_for_keyword = State()
    waiting_for_period_choice = State()  # выбор: готовый период или свой
    waiting_for_start_date = State()      # начало своего диапазона
    waiting_for_end_date = State()        # конец своего диапазона
    processing = State()                   # обработка данных