from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Optional

from api.client import ResaleListing

_PAGE_SIZE = 10


@dataclass
class _ResultsEntry:
    items: list[ResaleListing]
    ts: float = field(default_factory=time.monotonic)


class ResultsCache:
    _TTL = 300.0

    def __init__(self) -> None:
        self._data: dict[int, _ResultsEntry] = {}

    def set(self, gift_id: int, items: list[ResaleListing]) -> None:
        self._evict()
        self._data[gift_id] = _ResultsEntry(items=items)

    def get(self, gift_id: int) -> Optional[list[ResaleListing]]:
        self._evict()
        entry = self._data.get(gift_id)
        return entry.items if entry else None

    def get_page(self, gift_id: int, page: int) -> tuple[list[ResaleListing], bool]:
        items = self.get(gift_id) or []
        start = page * _PAGE_SIZE
        end = start + _PAGE_SIZE
        slice_ = items[start:end]
        has_next = len(items) > end
        return slice_, has_next

    def total(self, gift_id: int) -> int:
        items = self.get(gift_id)
        return len(items) if items else 0

    def _evict(self) -> None:
        now = time.monotonic()
        stale = [k for k, v in self._data.items() if now - v.ts > self._TTL]
        for k in stale:
            del self._data[k]
