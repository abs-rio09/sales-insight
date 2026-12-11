"""Local-only foundation configuration; provider support is intentionally absent."""

from dataclasses import dataclass
import os
from urllib.parse import urlsplit


@dataclass(frozen=True)
class Settings:
    allowed_origins: tuple[str, ...]

    def __post_init__(self) -> None:
        origins = self.allowed_origins
        if (not isinstance(origins, tuple) or not origins or len(origins) > 8
                or not all(isinstance(origin, str) for origin in origins)):
            raise ValueError('Configure explicit local development origins')
        for origin in origins:
            try:
                parsed = urlsplit(origin)
                port = parsed.port
                valid = (parsed.scheme == 'http' and parsed.hostname in {'localhost', '127.0.0.1'}
                         and port is not None and 1 <= port <= 65535
                         and parsed.username is None and parsed.password is None
                         and origin == f'http://{parsed.hostname}:{port}')
            except ValueError:
                valid = False
            if not valid:
                raise ValueError('Only explicit local HTTP origins are allowed in Batch 03')

    @classmethod
    def from_env(cls) -> 'Settings':
        raw = os.getenv('SI_ALLOWED_ORIGINS', 'http://localhost:3000,http://127.0.0.1:3000')
        origins = tuple(dict.fromkeys(x.strip() for x in raw.split(',') if x.strip()))
        return cls(origins)
