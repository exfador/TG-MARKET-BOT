from __future__ import annotations

import asyncio
import logging
import sys

from bot.app import BotApp, LoopPolicy
from core.config import ConfigLoader


class _PrettyFormatter(logging.Formatter):
    _LEVEL_COLOR = {
        logging.DEBUG: "\033[38;5;244m",
        logging.INFO: "\033[38;5;81m",
        logging.WARNING: "\033[38;5;220m",
        logging.ERROR: "\033[38;5;196m",
        logging.CRITICAL: "\033[1;38;5;196m",
    }
    _LEVEL_SHORT = {
        logging.DEBUG: "DBG",
        logging.INFO: "INF",
        logging.WARNING: "WRN",
        logging.ERROR: "ERR",
        logging.CRITICAL: "CRT",
    }
    _RESET = "\033[0m"
    _MAX_MESSAGE_LEN = 170

    def format(self, record: logging.LogRecord) -> str:
        time_txt = self.formatTime(record, "%Y-%m-%d %H:%M:%S")
        level = self._LEVEL_SHORT.get(record.levelno, "LOG")
        color = self._LEVEL_COLOR.get(record.levelno, "")
        message = record.getMessage().replace("\n", " | ")
        if len(message) > self._MAX_MESSAGE_LEN:
            message = message[: self._MAX_MESSAGE_LEN - 1].rstrip() + "…"
        base = f"{time_txt} | {level} | {record.name} | {message}"
        if sys.stdout.isatty() and color:
            return f"{color}{base}{self._RESET}"
        return base


def _setup_logging(debug: bool) -> None:
    level = logging.DEBUG if debug else logging.INFO
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(_PrettyFormatter())
    root = logging.getLogger()
    root.handlers.clear()
    root.addHandler(handler)
    root.setLevel(level)
    logging.getLogger("aiogram").setLevel(logging.DEBUG if debug else logging.INFO)
    logging.getLogger("pyrogram").setLevel(logging.DEBUG if debug else logging.WARNING)
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    except AttributeError:
        pass


def main() -> None:
    config = ConfigLoader().load()
    _setup_logging(config.debug)
    LoopPolicy().apply()
    app = BotApp(config)
    asyncio.run(app.run())


if __name__ == "__main__":
    main()
