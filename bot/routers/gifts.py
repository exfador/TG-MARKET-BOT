from __future__ import annotations

import html
import logging

from aiogram import F, Router
from aiogram.exceptions import TelegramBadRequest
from aiogram.types import CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, LinkPreviewOptions

from api.client import ResaleListing
from core.catalog import GiftCatalog    
from keyboards.builders import catalog_kb, listings_kb
from services.gift_fetcher import FetchError, GiftFetcher, GlobalCheapestItem
from services.state_store import ResultsCache

router = Router(name="gifts")

_catalog = GiftCatalog()
_cache = ResultsCache()
_log = logging.getLogger("router.gifts")
_global_cache: dict[int, tuple[int, list[GlobalCheapestItem]]] = {}
_GLOBAL_PAGE_SIZE = 20

_LINK_PREVIEW = LinkPreviewOptions(is_disabled=True)


async def _safe_edit(call: CallbackQuery, text: str, **kwargs) -> None:
    if not call.message:
        return
    try:
        await call.message.edit_text(
            text, link_preview_options=_LINK_PREVIEW, **kwargs
        )
    except TelegramBadRequest as exc:
        if "message is not modified" in str(exc).lower():
            return
        raise


def _listings_text(
    gift_name: str,
    items: list[ResaleListing],
    page: int,
    total_cached: int,
    fetcher: GiftFetcher,
) -> str:
    if not items:
        return (
            f"<b>🏷 {html.escape(gift_name)}</b>\n\n"
            "Предложений не найдено."
        )
    offset = page * 10
    lines: list[str] = [
        f"<b>🏷 {html.escape(gift_name)}</b>",
        f"<b>Top {min(10, total_cached)} floor</b>\n",
    ]
    for i, g in enumerate(items, start=offset + 1):
        price = fetcher.format_stars(g)
        link = html.escape(g.link)
        slug = html.escape(g.slug) if g.slug else "gift"
        lines.append(f'{i}) <a href="{link}">{slug}</a> — <b>{price}</b>')
    return "\n".join(lines)


def _global_kb(back_page: int, page: int, total_items: int) -> InlineKeyboardMarkup:
    total_pages = max(1, (total_items + _GLOBAL_PAGE_SIZE - 1) // _GLOBAL_PAGE_SIZE)
    nav: list[InlineKeyboardButton] = []
    if page > 0:
        nav.append(InlineKeyboardButton(text="◀️", callback_data=f"globalp:{back_page}:{page - 1}"))
    nav.append(InlineKeyboardButton(text=f"{page + 1}/{total_pages}", callback_data="noop"))
    if page < total_pages - 1:
        nav.append(InlineKeyboardButton(text="▶️", callback_data=f"globalp:{back_page}:{page + 1}"))
    return InlineKeyboardMarkup(
        inline_keyboard=[
            nav,
            [
                InlineKeyboardButton(text="🔄 Обновить", callback_data=f"global:{back_page}"),
            ],
            [
                InlineKeyboardButton(text="◀️ Назад к подаркам", callback_data=f"cat:{back_page}"),
            ],
        ]
    )


def _global_text(items: list[GlobalCheapestItem], page: int, total_all: int) -> str:
    if not items and total_all == 0:
        return "<b>🔥 Самые дешевые по всем</b>\n\nНичего не найдено."
    start = page * _GLOBAL_PAGE_SIZE
    page_items = items[start : start + _GLOBAL_PAGE_SIZE]
    if not page_items:
        return "<b>🔥 Самые дешевые по всем</b>\n\nСтраница пуста."
    lines: list[str] = [
        "<b>🔥 Самые дешевые по всем подаркам</b>",
        f"<b>Top {total_all} floor</b>\n",
    ]
    for idx, item in enumerate(page_items, start=start + 1):
        price = f"{item.listing.stars} ⭐️"
        gift_name = html.escape(item.gift.name)
        slug = html.escape(item.listing.slug) if item.listing.slug else gift_name
        link = html.escape(item.listing.link)
        lines.append(
            f'{idx}) {gift_name} — <a href="{link}">{slug}</a> — <b>{price}</b>'
        )
    return "\n".join(lines)


@router.callback_query(F.data == "noop")
async def noop_handler(call: CallbackQuery) -> None:
    await call.answer()


@router.callback_query(F.data.startswith("cat:"))
async def show_catalog(call: CallbackQuery) -> None:
    try:
        page = int(call.data.split(":")[1])
    except (IndexError, ValueError):
        page = 0
    _log.debug("action=cat user_id=%s page=%s", call.from_user.id, page)
    await call.answer()
    gifts = _catalog.all()
    await _safe_edit(
        call,
        "<b>ПОДАРКИ ТЕЛЕГРАММ МАРКЕТА</b>\n\nВыберите подарок, чтобы увидеть самые дешёвые предложения:",
        reply_markup=catalog_kb(gifts, page),
    )


@router.callback_query(F.data.startswith("gift:"))
async def show_gift_listings(call: CallbackQuery, fetcher: GiftFetcher) -> None:
    parts = call.data.split(":")
    try:
        gift_id = int(parts[1])
        back_page = int(parts[2]) if len(parts) > 2 else 0
    except (IndexError, ValueError):
        _log.warning("action=gift parse_error data=%s", call.data)
        await call.answer()
        return
    _log.debug("action=gift user_id=%s gift_id=%s back_page=%s", call.from_user.id, gift_id, back_page)

    entry = _catalog.by_id(gift_id)
    if not entry:
        _log.warning("action=gift missing gift_id=%s", gift_id)
        await call.answer("Подарок не найден", show_alert=True)
        return

    await call.answer()
    await _safe_edit(
        call,
        f"⏳ Загружаю предложения для <b>{html.escape(entry.name)}</b>…",
    )

    try:
        all_items = await fetcher.get_listings(entry)
    except FetchError as exc:
        _log.error("action=gift fetch_error gift_id=%s err=%s", gift_id, exc)
        await _safe_edit(
            call,
            f"❌ <b>Ошибка</b>\n\n{html.escape(str(exc))}",
            reply_markup=listings_kb(gift_id, back_page, has_next=False, next_page=1),
        )
        return

    _log.debug("action=gift fetched gift_id=%s total=%s", gift_id, len(all_items))
    _cache.set(gift_id, all_items)
    page_items, has_next = _cache.get_page(gift_id, 0)
    text = _listings_text(entry.name, page_items, 0, len(all_items), fetcher)
    kb = listings_kb(gift_id, back_page, has_next, next_page=1)
    await _safe_edit(call, text, reply_markup=kb)


@router.callback_query(F.data.startswith("global:"))
async def show_global_cheapest(call: CallbackQuery, fetcher: GiftFetcher) -> None:
    try:
        back_page = int(call.data.split(":")[1])
    except (IndexError, ValueError):
        back_page = 0
    _log.debug("action=global user_id=%s back_page=%s", call.from_user.id, back_page)
    await call.answer()
    await _safe_edit(
        call,
        "⏳ Собираю самые дешёвые предложения по всем подаркам…",
        reply_markup=_global_kb(back_page),
    )
    gifts = _catalog.all()
    _log.info("action=global scan_start total_gifts=%s", len(gifts))
    try:
        items = await fetcher.get_cheapest_across(gifts, top=200, per_gift_limit=2)
    except FetchError as exc:
        _log.error("action=global fetch_error err=%s", exc)
        await _safe_edit(
            call,
            f"❌ <b>Ошибка</b>\n\n{html.escape(str(exc))}",
            reply_markup=_global_kb(back_page, 0, 0),
        )
        return
    _global_cache[call.from_user.id] = (back_page, items)
    _log.info("action=global scan_done returned=%s", len(items))
    await _safe_edit(
        call,
        _global_text(items, page=0, total_all=len(items)),
        reply_markup=_global_kb(back_page, 0, len(items)),
    )


@router.callback_query(F.data.startswith("globalp:"))
async def show_global_page(call: CallbackQuery) -> None:
    parts = call.data.split(":")
    try:
        back_page = int(parts[1]) if len(parts) > 1 else 0
        page = int(parts[2]) if len(parts) > 2 else 0
    except (IndexError, ValueError):
        await call.answer()
        return
    cached = _global_cache.get(call.from_user.id)
    if not cached:
        await call.answer("Сначала нажмите «Получить самые дешевые»", show_alert=True)
        return
    _, items = cached
    total = len(items)
    max_page = max(0, (total - 1) // _GLOBAL_PAGE_SIZE) if total else 0
    page = max(0, min(page, max_page))
    await call.answer()
    await _safe_edit(
        call,
        _global_text(items, page=page, total_all=total),
        reply_markup=_global_kb(back_page, page, total),
    )


@router.callback_query(F.data.startswith("more:"))
async def show_more_listings(call: CallbackQuery, fetcher: GiftFetcher) -> None:
    parts = call.data.split(":")
    try:
        gift_id = int(parts[1])
        back_page = int(parts[2]) if len(parts) > 2 else 0
        page = int(parts[3]) if len(parts) > 3 else 1
    except (IndexError, ValueError):
        _log.warning("action=more parse_error data=%s", call.data)
        await call.answer()
        return
    _log.debug("action=more user_id=%s gift_id=%s back_page=%s page=%s", call.from_user.id, gift_id, back_page, page)

    entry = _catalog.by_id(gift_id)
    if not entry:
        _log.warning("action=more missing gift_id=%s", gift_id)
        await call.answer("Подарок не найден", show_alert=True)
        return

    cached = _cache.get(gift_id)
    if cached is None:
        await call.answer()
        await _safe_edit(
            call,
            f"⏳ Загружаю предложения для <b>{html.escape(entry.name)}</b>…",
        )
        try:
            cached = await fetcher.get_listings(entry)
        except FetchError as exc:
            _log.error("action=more fetch_error gift_id=%s err=%s", gift_id, exc)
            await _safe_edit(
                call,
                f"❌ <b>Ошибка</b>\n\n{html.escape(str(exc))}",
                reply_markup=listings_kb(gift_id, back_page, has_next=False, next_page=page),
            )
            return
        _cache.set(gift_id, cached)
        _log.debug("action=more cache_refilled gift_id=%s total=%s", gift_id, len(cached))

    await call.answer()
    page_items, has_next = _cache.get_page(gift_id, page)
    total = _cache.total(gift_id)
    _log.debug("action=more page_render gift_id=%s page=%s page_items=%s total=%s", gift_id, page, len(page_items), total)
    text = _listings_text(entry.name, page_items, page, total, fetcher)
    kb = listings_kb(gift_id, back_page, has_next, next_page=page + 1)
    await _safe_edit(call, text, reply_markup=kb)
