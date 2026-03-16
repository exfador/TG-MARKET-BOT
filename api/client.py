from __future__ import annotations

import asyncio
from dataclasses import dataclass
import logging
from pathlib import Path
from typing import Optional

@dataclass(frozen=True)
class ResaleListing:
    slug: str
    stars: int
    link: str


class ResaleError(Exception):
    pass


def _normalize_link(raw: str, slug: str) -> str:
    s = raw.strip()
    if s.startswith("https://") or s.startswith("http://"):
        return s
    if s.startswith("t.me/"):
        return "https://" + s
    if s.startswith("/"):
        return "https://t.me" + s
    if slug:
        return f"https://t.me/nft/{slug.strip()}"
    return ""


class _PyrogramImports:
    def __init__(self) -> None:
        try:
            from pyrogram import Client
            from pyrogram.errors import FloodWait, RPCError

            self.Client = Client
            self.FloodWait = FloodWait
            self.RPCError = RPCError
        except ImportError as exc:
            raise ResaleError(
                "Установите зависимости: pip install Kurigram tgcrypto"
            ) from exc


class ResaleClient:
    _LIMIT = 10
    _GLOBAL_SCAN_LIMIT = 4

    def __init__(self, sessions_dir: Path, proxy: Optional[dict] = None) -> None:
        self._sessions_dir = Path(sessions_dir)
        self._proxy = proxy
        self._lib: Optional[_PyrogramImports] = None
        self._log = logging.getLogger(self.__class__.__name__)

    def _imports(self) -> _PyrogramImports:
        if self._lib is None:
            self._lib = _PyrogramImports()
        return self._lib

    def _find_session(self) -> str:
        files = sorted(self._sessions_dir.glob("*.session"))
        if not files:
            raise ResaleError(
                f"Нет .session файлов в {self._sessions_dir}. "
                "Скопируйте файл сессии Pyrogram/Kurigram в папку sessions/"
            )
        return files[0].stem

    def _make_client(self, lib: _PyrogramImports):
        name = self._find_session()
        kwargs: dict = {"workdir": str(self._sessions_dir)}
        if self._proxy:
            kwargs["proxy"] = self._proxy
        return lib.Client(name, **kwargs)

    @staticmethod
    def _extract_listing(gift) -> Optional[ResaleListing]:
        slug = str(
            getattr(gift, "name", None) or getattr(gift, "title", None) or ""
        ).strip()
        resale = getattr(gift, "resale_parameters", None)
        stars = getattr(resale, "star_count", None) if resale is not None else None
        ton_only = bool(getattr(resale, "toncoin_only", False)) if resale is not None else False
        if (stars is None) or ton_only:
            return None
        raw_link = str(getattr(gift, "link", "") or "")
        link = _normalize_link(raw_link, slug)
        return ResaleListing(slug=slug, stars=int(stars), link=link)

    async def get_listings(self, gift_id: int) -> list[ResaleListing]:
        lib = self._imports()
        from pyrogram import enums

        app = self._make_client(lib)
        results: list[ResaleListing] = []
        self._log.debug("resale fetch start gift_id=%s", gift_id)
        try:
            async with app:
                async for gift in app.search_gifts_for_resale(
                    gift_id=gift_id,
                    order=enums.GiftForResaleOrder.PRICE,
                ):
                    listing = self._extract_listing(gift)
                    if listing is not None:
                        results.append(listing)
                        self._log.debug("resale item gift_id=%s stars=%s slug=%s", gift_id, listing.stars, listing.slug)
                    if len(results) >= self._LIMIT:
                        break
        except lib.FloodWait as exc:
            wait = int(getattr(exc, "value", 5))
            await asyncio.sleep(wait + 1)
            raise ResaleError(f"FloodWait {wait} сек — попробуйте позже")
        except lib.RPCError as exc:
            raise ResaleError(f"Telegram RPC ошибка: {exc}")
        except Exception as exc:
            raise ResaleError(f"Ошибка при получении данных: {exc}")
        self._log.debug("resale fetch done gift_id=%s count=%s", gift_id, len(results))
        return sorted(results, key=lambda x: x.stars)

    async def get_cheapest_for_many(
        self,
        gift_ids: list[int],
        per_gift_limit: int = 2,
    ) -> dict[int, list[ResaleListing]]:
        lib = self._imports()
        from pyrogram import enums

        app = self._make_client(lib)
        out: dict[int, list[ResaleListing]] = {}
        self._log.info("resale global scan start count=%s", len(gift_ids))
        try:
            async with app:
                for idx, gift_id in enumerate(gift_ids, start=1):
                    self._log.debug("resale global scan gift %s/%s id=%s", idx, len(gift_ids), gift_id)
                    picked: list[ResaleListing] = []
                    for attempt in range(2):
                        try:
                            async for gift in app.search_gifts_for_resale(
                                gift_id=gift_id,
                                order=enums.GiftForResaleOrder.PRICE,
                                limit=self._GLOBAL_SCAN_LIMIT,
                            ):
                                listing = self._extract_listing(gift)
                                if listing is not None:
                                    picked.append(listing)
                                    self._log.debug("resale global pick id=%s stars=%s slug=%s", gift_id, listing.stars, listing.slug)
                                if len(picked) >= max(1, int(per_gift_limit)):
                                    break
                            break
                        except lib.FloodWait as exc:
                            wait = int(getattr(exc, "value", 5))
                            self._log.warning("resale global floodwait id=%s wait=%s attempt=%s", gift_id, wait, attempt + 1)
                            await asyncio.sleep(wait + 1)
                            if attempt > 0:
                                break
                        except lib.RPCError as exc:
                            self._log.warning("resale global rpc skip id=%s err=%s", gift_id, exc)
                            break
                    if picked:
                        out[gift_id] = picked
                    else:
                        self._log.debug("resale global no-stars id=%s", gift_id)
        except Exception as exc:
            self._log.exception("resale global scan failed")
            raise ResaleError(f"Ошибка при получении данных: {exc}")
        self._log.info("resale global scan done found=%s", len(out))
        return out
