"""AINGurus lokal gelistirme sunucusu baslatici.

uvicorn'u programatik olarak calistirir.
Baslangicta config bilgilerini ve erisim URL'lerini yazdirir.

Kullanim:
    python run.py
    python3 run.py
"""

import uvicorn

from src.utils.config import config


def main() -> None:
    """Sunucuyu yapilandir ve baslat."""
    # Gemini key durumu
    gemini_status = (
        "SET"
        if config.GEMINI_API_KEY and "dummy" not in config.GEMINI_API_KEY.lower()
        else "DUMMY"
    )

    # Teams URL durumu
    teams_status = (
        "SET"
        if config.TEAMS_WEBHOOK_URL and "dummy" not in config.TEAMS_WEBHOOK_URL.lower()
        else "DUMMY"
    )

    print("=" * 50)
    print("AINGurus API Starting...")
    print(f"Host: {config.API_HOST}")
    print(f"Port: {config.API_PORT}")
    print(f"Debug: {config.DEBUG}")
    print(f"CORS: {config.CORS_ORIGINS}")
    print(f"Gemini Key: {gemini_status}")
    print(f"Teams URL: {teams_status}")
    print("=" * 50)
    print(f"\nSwagger UI: http://localhost:{config.API_PORT}/docs")
    print(f"ReDoc: http://localhost:{config.API_PORT}/redoc\n")

    uvicorn.run(
        "src.api:app",
        host=config.API_HOST,
        port=config.API_PORT,
        reload=config.DEBUG,
    )


if __name__ == "__main__":
    main()
