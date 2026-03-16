from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import FrozenSet, Optional


@dataclass(frozen=True)
class ProxyConfig:
    scheme: str
    hostname: str
    port: int
    username: Optional[str]
    password: Optional[str]

    def url(self) -> str:
        if self.username and self.password:
            return f"{self.scheme}://{self.username}:{self.password}@{self.hostname}:{self.port}"
        return f"{self.scheme}://{self.hostname}:{self.port}"

    def pyrogram_dict(self) -> dict:
        d: dict = {
            "scheme": self.scheme,
            "hostname": self.hostname,
            "port": self.port,
        }
        if self.username:
            d["username"] = self.username
        if self.password:
            d["password"] = self.password
        return d


@dataclass(frozen=True)
class AppConfig:
    bot_token: str
    sessions_dir: str
    authorized_user_ids: FrozenSet[int]
    proxy: Optional[ProxyConfig] = None
    proxy_enabled: bool = True
    debug: bool = False


class ConfigError(RuntimeError):
    pass


class ConfigLoader:
    def __init__(self, filename: str = "config.json") -> None:
        self._filename = filename

    def load(self, path: Path | None = None) -> AppConfig:
        p = self._resolve(path)
        raw = self._read_json(p)

        bot_token = str(raw.get("bot_token", "") or "").strip()
        sessions_dir = str(raw.get("sessions_dir", "sessions") or "sessions").strip()
        user_ids = self._parse_ids(raw.get("authorized_user_ids", []))

        if not bot_token or bot_token == "YOUR_BOT_TOKEN":
            raise ConfigError("config.json: укажите bot_token")
        if not user_ids:
            raise ConfigError("config.json: authorized_user_ids не может быть пустым")

        proxy = self._parse_proxy(raw.get("proxy"))
        proxy_enabled = bool(raw.get("proxy_enabled", True))
        debug = bool(raw.get("debug", False))

        return AppConfig(
            bot_token=bot_token,
            sessions_dir=sessions_dir,
            authorized_user_ids=frozenset(user_ids),
            proxy=proxy,
            proxy_enabled=proxy_enabled,
            debug=debug,
        )

    def _resolve(self, path: Path | None) -> Path:
        if path is not None:
            return path
        cwd_path = Path.cwd() / self._filename
        if cwd_path.exists():
            return cwd_path
        return Path(__file__).resolve().parents[1] / self._filename

    def _read_json(self, path: Path) -> dict:
        try:
            text = path.read_text(encoding="utf-8")
        except OSError as exc:
            raise ConfigError(f"Не удалось прочитать {path}") from exc
        try:
            obj = json.loads(text)
        except json.JSONDecodeError as exc:
            raise ConfigError(f"Невалидный JSON в {path}") from exc
        if not isinstance(obj, dict):
            raise ConfigError(f"{path}: должен быть объект")
        return obj

    def _parse_proxy(self, value: object) -> Optional[ProxyConfig]:
        if not isinstance(value, dict):
            return None
        scheme = str(value.get("scheme", "http") or "http").strip()
        hostname = str(value.get("hostname", "") or "").strip()
        if not hostname:
            return None
        try:
            port = int(value.get("port", 8080))
        except (TypeError, ValueError):
            port = 8080
        username = str(value.get("username", "") or "").strip() or None
        password = str(value.get("password", "") or "").strip() or None
        return ProxyConfig(
            scheme=scheme,
            hostname=hostname,
            port=port,
            username=username,
            password=password,
        )

    def _parse_ids(self, value: object) -> list[int]:
        if value is None:
            return []
        items = value if isinstance(value, (list, tuple)) else [value]
        result: list[int] = []
        for x in items:
            try:
                i = int(str(x).strip())
                if i > 0:
                    result.append(i)
            except (ValueError, TypeError):
                continue
        return result
