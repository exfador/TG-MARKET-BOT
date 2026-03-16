from __future__ import annotations

from dataclasses import dataclass
import logging

from api.client import ResaleClient, ResaleError, ResaleListing
from core.catalog import GiftEntry


class FetchError(Exception):
    pass


@dataclass(frozen=True)
class GlobalCheapestItem:
    gift: GiftEntry
    listing: ResaleListing


class GiftFetcher:
    def __init__(self, client: ResaleClient) -> None:
        self._client = client
        self._log = logging.getLogger(self.__class__.__name__)

    async def get_listings(self, entry: GiftEntry) -> list[ResaleListing]:
        self._log.debug("start gift listings fetch gift=%s id=%s", entry.name, entry.gift_id)
        try:
            items = await self._client.get_listings(entry.gift_id)
            self._log.debug("done gift listings fetch gift=%s count=%s", entry.name, len(items))
            return items
        except ResaleError as exc:
            self._log.error("gift listings fetch error gift=%s id=%s err=%s", entry.name, entry.gift_id, exc)
            raise FetchError(str(exc)) from exc
        except Exception as exc:
            self._log.exception("gift listings unexpected error gift=%s id=%s", entry.name, entry.gift_id)
            raise FetchError(f"Неожиданная ошибка: {exc}") from exc

    async def get_cheapest_across(
        self,
        entries: list[GiftEntry],
        top: int = 200,
        per_gift_limit: int = 2,
    ) -> list[GlobalCheapestItem]:
        self._log.info("global cheapest scan started gifts=%s top=%s", len(entries), top)
        try:
            by_id = await self._client.get_cheapest_for_many(
                [e.gift_id for e in entries],
                per_gift_limit=per_gift_limit,
            )
            self._log.debug("global cheapest raw found=%s", len(by_id))
            items: list[GlobalCheapestItem] = []
            for entry in entries:
                listings = by_id.get(entry.gift_id)
                if not listings:
                    self._log.debug("skip no-stars gift=%s id=%s", entry.name, entry.gift_id)
                    continue
                for listing in listings:
                    self._log.debug("pick gift=%s stars=%s slug=%s", entry.name, listing.stars, listing.slug)
                    items.append(GlobalCheapestItem(gift=entry, listing=listing))
            items.sort(key=lambda x: (x.listing.stars, x.gift.name.lower()))
            self._log.info("global cheapest sorted total=%s", len(items))
            if top > 0:
                self._log.info("global cheapest done returned=%s", min(top, len(items)))
                return items[:top]
            self._log.info("global cheapest done returned=%s", len(items))
            return items
        except ResaleError as exc:
            self._log.error("global cheapest error: %s", exc)
            raise FetchError(str(exc)) from exc
        except Exception as exc:
            self._log.exception("global cheapest unexpected error")
            raise FetchError(f"Неожиданная ошибка: {exc}") from exc

    @staticmethod
    def format_stars(listing: ResaleListing) -> str:
        return f"{listing.stars} ⭐️"
