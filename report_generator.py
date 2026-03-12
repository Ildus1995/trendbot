import pandas as pd
import matplotlib.pyplot as plt
from datetime import datetime
import io


async def generate_excel_report(data):
    """Создаёт Excel-файл с данными"""
    # Создаём DataFrame
    df = pd.DataFrame(data["dynamics"])

    # Добавляем сводную информацию
    summary = pd.DataFrame([{
        "Параметр": "Ключевое слово",
        "Значение": data["keyword"]
    }, {
        "Параметр": "Всего показов",
        "Значение": data["total_shows"]
    }])

    # Создаём Excel-файл в памяти
    output = io.BytesIO()
    with pd.ExcelWriter(output, engine='openpyxl') as writer:
        summary.to_excel(writer, sheet_name='Сводка', index=False)
        df.to_excel(writer, sheet_name='Динамика', index=False)

    output.seek(0)
    return output


async def generate_chart(data):
    """Создаёт график динамики"""
    df = pd.DataFrame(data["dynamics"])
    df['date'] = pd.to_datetime(df['date'])
    df = df.sort_values('date')

    plt.figure(figsize=(10, 6))
    plt.plot(df['date'], df['shows'], marker='o', linestyle='-', linewidth=2, markersize=4)
    plt.title(f'Динамика интереса: {data["keyword"]}')
    plt.xlabel('Дата')
    plt.ylabel('Количество показов')
    plt.grid(True, alpha=0.3)
    plt.xticks(rotation=45)
    plt.tight_layout()

    # Сохраняем в память
    img_data = io.BytesIO()
    plt.savefig(img_data, format='png', dpi=100)
    img_data.seek(0)
    plt.close()

    return img_data


def generate_text_report(data):
    """Генерирует текстовый отчёт"""
    total = data["total_shows"]
    avg = sum(d["shows"] for d in data["dynamics"]) / len(data["dynamics"])
    max_day = max(data["dynamics"], key=lambda x: x["shows"])

    report = f"📊 *Отчёт по запросу:* {data['keyword']}\n\n"
    report += f"📈 *Всего показов за период:* {total:,}\n"
    report += f"📉 *Среднее в день:* {avg:.0f}\n"
    report += f"🔥 *Пиковый день:* {max_day['date']} — {max_day['shows']} показов\n\n"

    return report