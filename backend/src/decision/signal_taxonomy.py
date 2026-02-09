"""Sinyal agirliklari, korelasyon boost carpanlari ve karar esikleri.

Tum konfigurasyon burada merkezi olarak tanimlanir.
Risk skoru hesaplamasi, karar esikleri ve tahmini kullanici
sayilari bu modul uzerinden yonetilir.
"""

from __future__ import annotations


# =============================================================================
# SINYAL AGIRLIKLARI
# =============================================================================

# Her metrik adi icin agirlik degeri. Risk skoru hesaplanirken kullanilir.
# Yuksek agirlik = o sinyaldeki anomali daha ciddi kabul edilir.
SIGNAL_WEIGHTS: dict[str, float] = {
    # Firebase - Error (yuksek etki)
    "crash_rate": 3.0,
    "anr_rate": 2.5,
    "hang_rate": 2.5,

    # Firebase - Performance (orta etki)
    "startup_time": 1.5,
    "launch_time": 1.5,
    "screen_render_time": 1.0,

    # Instana - Backend (orta-yuksek etki)
    "api_latency": 2.0,
    "api_latency_auth_service": 2.0,
    "api_latency_transfer_service": 2.0,
    "error_rate": 2.5,
    "dependency_health": 3.0,

    # Dataroid - Behavioral (orta etki)
    "funnel_completion": 1.5,
    "session_duration": 1.0,

    # Logs (orta etki)
    "domain_error_count": 2.0,
    "error_signature_SGK_QUERY_TIMEOUT": 1.0,
    "error_signature_AUTH_TOKEN_EXPIRED": 1.0,
    "error_signature_TRANSFER_VALIDATION_FAIL": 1.0,
}


# =============================================================================
# KORELASYON BOOST CARPANLARI
# =============================================================================

# Birden fazla kaynaktan gelen sinyaller korele oldugunda risk skoru yukselir.
CORRELATION_BOOST: dict[int, float] = {
    1: 1.0,   # Tek kaynak - boost yok
    2: 1.5,   # 2 kaynak korele
    3: 2.0,   # 3+ kaynak korele
}


def get_correlation_boost(correlated_source_count: int) -> float:
    """Korele kaynak sayisina gore boost carpani dondur.

    3'ten fazla kaynak icin de 2.0 kullanilir.

    Args:
        correlated_source_count: Benzersiz korele kaynak sayisi.

    Returns:
        Boost carpani (1.0, 1.5 veya 2.0).
    """
    if correlated_source_count >= 3:
        return 2.0
    return CORRELATION_BOOST.get(correlated_source_count, 1.0)


# =============================================================================
# PLATFORM BOOST
# =============================================================================

# Ayni anomali hem Android hem iOS'ta gorulurse ek carpan uygulanir.
PLATFORM_BOOST: float = 1.3


# =============================================================================
# KARAR ESIKLERI
# =============================================================================

DECISION_THRESHOLDS: dict[str, tuple[int, int]] = {
    "CONTINUE": (0, 30),    # Risk 0-30: rollout devam
    "PAUSE": (30, 60),      # Risk 30-60: rollout durdur, arastir
    "STOP": (60, 100),      # Risk 60-100: rollout geri al
}


# =============================================================================
# ANOMALI ESIKLERI
# =============================================================================

# Yuzde degisim bazli anomali esikleri
ANOMALY_THRESHOLDS: dict[str, float] = {
    "warning": 15.0,   # %15+ sapma = uyari
    "critical": 50.0,  # %50+ sapma = kritik
}


# =============================================================================
# NORMALIZASYON
# =============================================================================

# Logaritmik normalizasyon carpani.
# Ham skor * boost'lar uygulandiktan sonra logaritmik normalizasyon yapilir:
#   normalized = min(100, int(log1p(boosted_score) * NORMALIZATION_K))
# Kalibre edilmis degerler:
#   Senaryo A (boosted~0) → score~5  (CONTINUE)
#   Senaryo B (boosted~91) → score~49 (PAUSE)
#   Senaryo C (boosted~1318) → score~79 (STOP)
NORMALIZATION_K: float = 11.0

# Tum sinyaller NORMAL oldugunda minimum skor (baseline noise)
BASELINE_FLOOR_SCORE: int = 5


# =============================================================================
# TAHMINI KULLANICI SAYILARI
# =============================================================================

# Demo icin sabit degerler (device_model bazli)
ESTIMATED_USERS: dict[str, int] = {
    "Samsung Galaxy S24": 25000,
    "Samsung Galaxy A14": 45000,
    "Google Pixel 8": 8000,
    "iPhone 15": 30000,
    "iPhone SE": 12000,
    "iPad Air": 5000,
}


# =============================================================================
# YARDIMCI FONKSIYONLAR
# =============================================================================


def get_default_weight(metric_name: str) -> float:
    """Metrik adi icin agirlik dondur. Bilinmeyen metrikler icin 1.0.

    Args:
        metric_name: Metrik adi.

    Returns:
        Agirlik degeri.
    """
    return SIGNAL_WEIGHTS.get(metric_name, 1.0)
