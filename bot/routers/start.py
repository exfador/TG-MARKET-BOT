from __future__ import annotations

from aiogram import Router
from aiogram.filters import CommandStart
from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup, Message

from core.catalog import GiftCatalog
from keyboards.builders import catalog_kb

router = Router(name="start")

_catalog = GiftCatalog()


@router.message(CommandStart())
async def cmd_start(message: Message) -> None:
    gifts = _catalog.all()
    base_kb = catalog_kb(gifts, 0)
    rows = [list(row) for row in base_kb.inline_keyboard]
    rows.append(
        [
            InlineKeyboardButton(
                text="Дешевая накрутка - neversmm.ru",
                url="https://neversmm.ru",
            )
        ]
    )
    rows.append(
        [
            InlineKeyboardButton(
                text="Разработчик - @exfador",
                url="https://t.me/exfador",
            )
        ]
    )
    await message.answer(
        "<b>ПОДАРКИ ТЕЛЕГРАММ МАРКЕТА</b>\n\n"
        "Выберите подарок, чтобы увидеть самые дешёвые предложения:",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=rows),
    )
