"""Cross-platform configuration for ClauseGuard backend."""

from __future__ import annotations

import base64
import os
import secrets
from dataclasses import dataclass, field
from pathlib import Path

from dotenv import load_dotenv


def find_repo_root() -> Path:
    here = Path(__file__).resolve()
    for parent in here.parents:
        if (parent / "backend").is_dir() and (parent / ".env.example").is_file():
            return parent
    return Path.cwd()


@dataclass
class Settings:
    repo_root: Path = field(default_factory=find_repo_root)
    gemini_api_key: str | None = None
    gemini_model: str = "gemini-4-hydrogen"
    gemini_fallback_models: tuple[str, ...] = ("gemini-3.5-flash-lite", "gemini-3.1-flash-lite")
    vault_key_b64: str = ""
    vault_key_ephemeral: bool = False
    storage_dir: Path = field(default_factory=lambda: Path("storage"))
    max_upload_mb: int = 50
    max_pdf_pages: int = 200
    ephemeral_default: bool = True
    backend_host: str = "127.0.0.1"
    backend_port: int = 8001
    cors_origins: tuple[str, ...] = ("http://localhost:3001", "http://127.0.0.1:3001")

    def __post_init__(self) -> None:
        if not self.storage_dir.is_absolute():
            self.storage_dir = (self.repo_root / self.storage_dir).resolve()
        self.storage_dir.mkdir(parents=True, exist_ok=True)
        (self.storage_dir / "vault").mkdir(parents=True, exist_ok=True)
        if not self.vault_key_b64:
            # Generate an in-memory key if unset so encrypted vault still works safely for the session
            self.vault_key_b64 = base64.urlsafe_b64encode(secrets.token_bytes(32)).decode()
            self.vault_key_ephemeral = True

    @property
    def db_path(self) -> Path:
        return self.storage_dir / "clauseguard.db"

    @property
    def db_url(self) -> str:
        return f"sqlite:///{self.db_path.as_posix()}"

    @property
    def vault_dir(self) -> Path:
        return self.storage_dir / "vault"

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def vault_key_bytes(self) -> bytes:
        raw = base64.urlsafe_b64decode(self.vault_key_b64.encode())
        if len(raw) != 32:
            raise ValueError("CLAUSEGUARD_VAULT_KEY must decode to exactly 32 bytes (AES-256).")
        return raw

    @classmethod
    def from_env(cls, env_file: Path | None = None) -> "Settings":
        root = find_repo_root()
        target = env_file or (root / ".env")
        if target.exists():
            load_dotenv(target, override=False)

        raw_key = (os.getenv("GEMINI_API_KEY") or "").strip()
        api_key = None if raw_key in {"", "your_gemini_api_key_here"} else raw_key

        fallbacks = tuple(
            m.strip()
            for m in os.getenv(
                "GEMINI_FALLBACK_MODELS", "gemini-3.5-flash-lite,gemini-3.1-flash-lite"
            ).split(",")
            if m.strip()
        )
        origins = tuple(
            o.strip()
            for o in os.getenv(
                "CORS_ORIGINS", "http://localhost:3001,http://127.0.0.1:3001"
            ).split(",")
            if o.strip()
        )
        ephemeral = os.getenv("EPHEMERAL_DEFAULT", "true").strip().lower() in {"1", "true", "yes"}

        return cls(
            repo_root=root,
            gemini_api_key=api_key,
            gemini_model=os.getenv("GEMINI_MODEL", "gemini-4-hydrogen").strip(),
            gemini_fallback_models=fallbacks,
            vault_key_b64=(os.getenv("CLAUSEGUARD_VAULT_KEY") or "").strip(),
            storage_dir=Path(os.getenv("STORAGE_PATH", "storage")),
            max_upload_mb=int(os.getenv("MAX_UPLOAD_MB", "50")),
            max_pdf_pages=int(os.getenv("MAX_PDF_PAGES", "200")),
            ephemeral_default=ephemeral,
            backend_host=os.getenv("BACKEND_HOST", "127.0.0.1").strip(),
            backend_port=int(os.getenv("BACKEND_PORT", "8001")),
            cors_origins=origins,
        )


_SETTINGS_CACHE: Settings | None = None


def get_settings() -> Settings:
    global _SETTINGS_CACHE
    if _SETTINGS_CACHE is None:
        _SETTINGS_CACHE = Settings.from_env()
    return _SETTINGS_CACHE


def reset_settings_cache() -> None:
    global _SETTINGS_CACHE
    _SETTINGS_CACHE = None
