"""Loopback-only uvicorn entrypoint."""

from __future__ import annotations

import uvicorn

from studio.api.app import create_app
from studio.config import Settings


def main() -> None:
    settings = Settings()
    if settings.host != "127.0.0.1":
        raise RuntimeError("API must bind to 127.0.0.1 only.")
    app = create_app(settings)
    uvicorn.run(app, host=settings.host, port=settings.port, log_level="info")


if __name__ == "__main__":
    main()
