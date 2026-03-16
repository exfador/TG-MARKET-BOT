from __future__ import annotations

import asyncio
import logging
import platform
import ssl
from pathlib import Path
from typing import Optional

from aiogram import Bot, Dispatcher
from aiogram.client.default import DefaultBotProperties
from aiogram.client.session.aiohttp import AiohttpSession
from aiogram.enums import ParseMode

from api.client import ResaleClient
from bot.middlewares.auth import AuthMiddleware
from bot.routers.gifts import router as gifts_router
from bot.routers.start import router as start_router
from core.config import AppConfig, ProxyConfig
from services.gift_fetcher import GiftFetcher


class LoopPolicy:
    def apply(self) -> None:
        if platform.system().lower().startswith("win"):
            try:
                asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
            except AttributeError:
                pass


class BotApp:
    def __init__(self, config: AppConfig) -> None:
        self._config = config
        self._log = logging.getLogger(self.__class__.__name__)

    def _sessions_dir(self) -> Path:
        p = Path(self._config.sessions_dir)
        if not p.is_absolute():
            p = Path.cwd() / p
        p.mkdir(parents=True, exist_ok=True)
        return p

    @staticmethod
    def _no_verify_ssl() -> ssl.SSLContext:
        ctx = ssl.create_default_context()
        ctx.check_hostname = False
        ctx.verify_mode = ssl.CERT_NONE
        return ctx

    @staticmethod
    def _proxy_label(proxy: ProxyConfig) -> str:
        auth = f"{proxy.username}@" if proxy.username else ""
        return f"{proxy.scheme}://{auth}{proxy.hostname}:{proxy.port}"

    def _make_bot(self, proxy: Optional[ProxyConfig]) -> Bot:
        if proxy and self._config.proxy_enabled:
            session = AiohttpSession(proxy=proxy.url())
            session._connector_init["ssl"] = self._no_verify_ssl()
            self._log.info("aiogram прокси: %s | ssl_verify=off", self._proxy_label(proxy))
        else:
            session = AiohttpSession()
            if proxy:
                self._log.info("aiogram прокси: отключён (proxy_enabled=false)")
        return Bot(
            token=self._config.bot_token,
            session=session,
            default=DefaultBotProperties(parse_mode=ParseMode.HTML),
        )

    async def run(self) -> None:
        proxy = self._config.proxy
        pyrogram_proxy = None
        if proxy and self._config.proxy_enabled:
            pyrogram_proxy = proxy.pyrogram_dict()
            self._log.info("pyrogram прокси: %s", self._proxy_label(proxy))
        else:
            self._log.info("pyrogram прокси: off")

        sessions_dir = self._sessions_dir()
        client = ResaleClient(sessions_dir=sessions_dir, proxy=pyrogram_proxy)
        fetcher = GiftFetcher(client)

        bot = self._make_bot(proxy)
        dp = Dispatcher()

        auth = AuthMiddleware(self._config.authorized_user_ids)
        dp.message.outer_middleware(auth)
        dp.callback_query.outer_middleware(auth)

        dp.include_router(start_router)
        dp.include_router(gifts_router)

        self._log.info("Бот запущен")
        try:
            await dp.start_polling(
                bot,
                allowed_updates=dp.resolve_used_update_types(),
                fetcher=fetcher,
            )
        finally:
            await bot.session.close()
            self._log.info("Бот остановлен")
