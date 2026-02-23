import os
from dotenv import load_dotenv

load_dotenv("./.env")

import json
from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command
from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.enums import ChatAction
from openai import AsyncOpenAI  # Используем асинхронный клиент
import asyncio
import tempfile
from datetime import datetime

# from user_states import user_states
# from keyboards.main_keyboard import get_keyboard
# from dispatcher import dp, bot

BOT_TOKEN = os.environ.get("TG_TOKEN")
MODEL_NAME = "Qwen/Qwen3-1.7B"

# Глобальное хранилище состояний пользователей
user_states = {}

# Инициализация бота
bot = Bot(token=BOT_TOKEN)
dp = Dispatcher()


client = AsyncOpenAI(
    base_url="http://localhost:8080/v1",
    api_key="EMPTY",
)


def get_keyboard(user_id: int) -> InlineKeyboardMarkup:
    """Создает клавиатуру с кнопкой переключения режима размышлений"""
    is_enabled = user_states[user_id]["enable_thinking"]
    status = "ВКЛ" if is_enabled else "ВЫКЛ"
    text = f"🧠 Размышления: {status}"

    temp = user_states[user_id]["temperature"]
    temp_text = f"🌡 Температура: {temp:.1f}"

    return InlineKeyboardMarkup(
        inline_keyboard=[
            [InlineKeyboardButton(text=text, callback_data="toggle_reasoning")],
            [InlineKeyboardButton(text=temp_text, callback_data="show_temp_menu")],
            [
                InlineKeyboardButton(
                    text="📥 Скачать историю", callback_data="download_history"
                )
            ],
        ]
    )


@dp.callback_query(lambda c: c.data == "toggle_reasoning")
async def toggle_reasoning(callback: types.CallbackQuery):
    """Переключение режима размышлений"""
    user_id = callback.from_user.id

    # Инициализация состояния при первом нажатии
    if user_id not in user_states:
        user_states[user_id] = {"enable_thinking": True, "history": []}

    # Меняем состояние
    user_states[user_id]["enable_thinking"] = not user_states[user_id][
        "enable_thinking"
    ]
    new_status = "ВКЛ" if user_states[user_id]["enable_thinking"] else "ВЫКЛ"

    try:
        await callback.message.edit_reply_markup(reply_markup=get_keyboard(user_id))
    except Exception:
        pass

    await callback.answer(f"Режим размышлений: {new_status}")


@dp.callback_query(lambda c: c.data == "download_history")
async def download_history(callback: types.CallbackQuery):
    """Формирует историю диалога в TXT-файл и отправляет пользователю"""
    user_id = callback.from_user.id

    # Проверяем, есть ли история у пользователя
    if user_id not in user_states or not user_states[user_id]["history"]:
        await callback.answer("История диалога пуста", show_alert=True)
        return

    # Показываем статус "печатает" во время формирования файла
    await bot.send_chat_action(
        chat_id=callback.message.chat.id, action=ChatAction.UPLOAD_DOCUMENT
    )

    try:
        # Формируем содержимое файла
        history_content = f"История диалога с ботом\nДата: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n{'='*50}\n\n"

        for msg in user_states[user_id]["history"]:
            timestamp = datetime.now().strftime("%H:%M:%S")
            if msg["role"] == "user":
                history_content += (
                    f"[{timestamp}] 👤 Вы:\n{msg['content']}\n\n{'-'*30}\n\n"
                )
            elif msg["role"] == "assistant":
                history_content += (
                    f"[{timestamp}] 🤖 Бот:\n{msg['content']}\n\n{'-'*30}\n\n"
                )

        # Создаем временный файл
        with tempfile.NamedTemporaryFile(
            mode="w+", suffix=".txt", delete=False, encoding="utf-8"
        ) as temp_file:
            temp_file.write(history_content)
            temp_file_path = temp_file.name

        # Отправляем файл
        await bot.send_document(
            chat_id=callback.message.chat.id,
            document=types.FSInputFile(
                temp_file_path, filename=f"dialog_history_{user_id}.txt"
            ),
            caption="📜 Ваша история диалога",
        )

        # Удаляем временный файл
        os.unlink(temp_file_path)

        await callback.answer("История успешно сформирована!")

    except Exception as e:
        await callback.answer(
            f"Ошибка при формировании истории: {str(e)}", show_alert=True
        )
        # Убедимся, что временный файл удален даже при ошибке
        if "temp_file_path" in locals() and os.path.exists(temp_file_path):
            os.unlink(temp_file_path)


@dp.callback_query(lambda c: c.data == "show_temp_menu")
async def show_temp_menu(callback: types.CallbackQuery):
    """Показывает меню выбора температуры"""
    user_id = callback.from_user.id

    # Значения температуры для выбора
    temp_values = [0.1, 0.3, 0.5, 0.7, 1.0, 1.5, 2.0]
    current_temp = user_states[user_id]["temperature"]

    # Создаем кнопки с вариантами температуры
    buttons = []
    for temp in temp_values:
        mark = "✅ " if abs(temp - current_temp) < 0.01 else ""
        buttons.append(
            [
                InlineKeyboardButton(
                    text=f"{mark}{temp}", callback_data=f"set_temp_{temp}"
                )
            ]
        )

    # Добавляем кнопку возврата
    buttons.append([InlineKeyboardButton(text="🔙 Назад", callback_data="main_menu")])

    markup = InlineKeyboardMarkup(inline_keyboard=buttons)

    try:
        await callback.message.edit_reply_markup(reply_markup=markup)
    except Exception:
        pass  # Игнорируем ошибки редактирования

    await callback.answer()


@dp.callback_query(lambda c: c.data.startswith("set_temp_"))
async def set_temperature(callback: types.CallbackQuery):
    """Устанавливает выбранное значение температуры"""
    user_id = callback.from_user.id
    temp_value = float(callback.data.split("_")[2])

    # Сохраняем новое значение температуры
    user_states[user_id]["temperature"] = temp_value

    # Возвращаемся к основному меню
    try:
        await callback.message.edit_reply_markup(reply_markup=get_keyboard(user_id))
    except Exception:
        pass

    await callback.answer(f"Температура установлена: {temp_value}")


@dp.callback_query(lambda c: c.data == "main_menu")
async def back_to_main(callback: types.CallbackQuery):
    """Возвращает в главное меню"""
    user_id = callback.from_user.id

    try:
        await callback.message.edit_reply_markup(reply_markup=get_keyboard(user_id))
    except Exception:
        pass

    await callback.answer()


async def send_to_vllm(
    messages: list, enable_thinking: bool, temperature: float, max_tokens: int = 512
) -> dict:
    """Отправляет запрос к vLLM через OpenAI клиент (асинхронная версия)"""
    try:
        response = await client.chat.completions.create(
            model=MODEL_NAME,
            messages=messages,
            temperature=temperature,
            max_tokens=max_tokens,
            extra_body={"chat_template_kwargs": {"enable_thinking": enable_thinking}},
        )
        return response
    except Exception as e:
        raise RuntimeError(f"Ошибка при обращении к vLLM: {str(e)}")


@dp.message(Command("start"))
async def cmd_start(message: types.Message):
    """Обработчик команды /start"""
    user_id = message.from_user.id

    # Инициализация состояния пользователя
    if user_id not in user_states:
        user_states[user_id] = {"enable_thinking": False, "history": [], "temperature": 0.7}

    welcome_text = (
        "🤖 Добро пожаловать в AI-бот!\n\n"
        "Я могу общаться с языковой моделью в двух режимах:\n"
        "- С размышлениями (показывает процесс мышления)\n"
        "- Без размышлений (только финальный ответ)\n\n"
        "Нажмите кнопку ниже, чтобы переключить режим."
    )

    await message.answer(welcome_text, reply_markup=get_keyboard(user_id))


@dp.message()
async def handle_message(message: types.Message):
    """Основной обработчик сообщений"""
    user_id = message.from_user.id

    # Инициализация состояния
    if user_id not in user_states:
        user_states[user_id] = {"enable_thinking": True, "history": []}

    # Добавляем сообщение пользователя в историю
    user_states[user_id]["history"].append({"role": "user", "content": message.text})

    # Показываем статус "печатает"
    await bot.send_chat_action(chat_id=message.chat.id, action=ChatAction.TYPING)

    try:
        # Отправляем запрос к vLLM
        response = await send_to_vllm(
            messages=user_states[user_id]["history"][-8:], # 8 последних сообщений
            enable_thinking=user_states[user_id]["enable_thinking"],
            temperature=user_states[user_id]["temperature"],
            max_tokens=256,
        )

        # Извлекаем содержимое ответа
        try:
            assistant_content = response.choices[0].message.content
            reasoning_content = response.choices[0].message.reasoning_content
        except (json.JSONDecodeError, TypeError):
            reasoning_content = ""
            content = ""

        # Обработка ответа в зависимости от режима
        if user_states[user_id]["enable_thinking"]:
            # При включенном режиме размышлений показываем обе части
            full_response = (
                f"🔍 <b>Размышления модели:</b>\n{reasoning_content}\n\n"
                f"💡 <b>Финальный ответ:</b>\n{assistant_content}"
            )
            user_states[user_id]["history"].append(
                {"role": "assistant", "content": assistant_content}
            )
        else:
            # Режим без размышлений - берем только reasoning_content
            full_response = f"💡 <b>Ответ:</b>\n{reasoning_content}"
            user_states[user_id]["history"].append(
                {"role": "assistant", "content": reasoning_content}
            )

        # Отправляем результат пользователю
        await message.answer(
            full_response, reply_markup=get_keyboard(user_id), parse_mode="HTML"
        )

    except Exception as e:
        error_msg = (
            f"❌ Ошибка при обработке запроса:\n<code>{str(e)}</code>\n\n"
            "Проверьте:\n"
            "- Запущен ли vLLM на localhost:8080\n"
            "- Корректно ли имя модели\n"
            "- Достаточно ли ресурсов у сервера"
        )
        await message.answer(error_msg, parse_mode="HTML")


async def main():
    """Запуск бота"""
    print("Бот запущен. Ожидание сообщений...")
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
