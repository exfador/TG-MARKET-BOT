from __future__ import annotations

from math import ceil

from aiogram.types import InlineKeyboardButton, InlineKeyboardMarkup

from core.catalog import GiftEntry

_CATALOG_PAGE_SIZE = 8
_COLS = 2


class CatalogKeyboard:
    def __init__(self, gifts: list[GiftEntry]) -> None:
        self._gifts = gifts

    def total_pages(self) -> int:
        return max(1, ceil(len(self._gifts) / _CATALOG_PAGE_SIZE))

    def build(self, page: int) -> InlineKeyboardMarkup:
        total_pages = self.total_pages()
        page = max(0, min(page, total_pages - 1))

        start = page * _CATALOG_PAGE_SIZE
        end = min(len(self._gifts), start + _CATALOG_PAGE_SIZE)
        slice_ = self._gifts[start:end]

        rows: list[list[InlineKeyboardButton]] = []
        for i in range(0, len(slice_), _COLS):
            row = [
                InlineKeyboardButton(
                    text=g.name,
                    callback_data=f"gift:{g.gift_id}:{page}",
                )
                for g in slice_[i : i + _COLS]
            ]
            rows.append(row)

        nav: list[InlineKeyboardButton] = []
        if page > 0:
            nav.append(InlineKeyboardButton(text="◀️", callback_data=f"cat:{page - 1}"))
        nav.append(
            InlineKeyboardButton(
                text=f"{page + 1} / {total_pages}",
                callback_data="noop",
            )
        )
        if page < total_pages - 1:
            nav.append(InlineKeyboardButton(text="▶️", callback_data=f"cat:{page + 1}"))
        rows.append(nav)
        rows.append(
            [
                InlineKeyboardButton(
                    text="💸 Получить самые дешевые",
                    callback_data=f"global:{page}",
                )
            ]
        )

        return InlineKeyboardMarkup(inline_keyboard=rows)


class ListingsKeyboard:
    def build(
        self,
        gift_id: int,
        back_page: int,
        has_next: bool,
        next_page: int,
    ) -> InlineKeyboardMarkup:
        nav: list[InlineKeyboardButton] = [
            InlineKeyboardButton(text="◀️ Назад к подаркам", callback_data=f"cat:{back_page}"),
        ]
        if has_next:
            nav.append(
                InlineKeyboardButton(
                    text="Ещё ▶️",
                    callback_data=f"more:{gift_id}:{back_page}:{next_page}",
                )
            )
        return InlineKeyboardMarkup(inline_keyboard=[nav])


def catalog_kb(gifts: list[GiftEntry], page: int) -> InlineKeyboardMarkup:
    return CatalogKeyboard(gifts).build(page)


def listings_kb(
    gift_id: int,
    back_page: int,
    has_next: bool,
    next_page: int,
) -> InlineKeyboardMarkup:
    return ListingsKeyboard().build(gift_id, back_page, has_next, next_page)
