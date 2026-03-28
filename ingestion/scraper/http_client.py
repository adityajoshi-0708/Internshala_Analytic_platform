"""
ingestion/scraper/http_client.py
─────────────────────────────────
Handles all outbound HTTP:
  • random user-agent rotation
  • exponential back-off retry (configurable)
  • timeout + HTTP-error handling
  • returns raw html or raises a typed exception
"""

import random
import time
import logging

import requests
from requests.exceptions import HTTPError, ReadTimeout, ConnectionError

from ingestion.config.settings import REQUEST_TIMEOUT, MIN_DELAY, MAX_DELAY, USER_AGENTS

logger = logging.getLogger(__name__)


class FetchError(Exception):
    """Raised when a URL cannot be fetched after all retries."""
    def __init__(self, url: str, reason: str):
        self.url = url
        self.reason = reason
        super().__init__(f"[FetchError] {reason} → {url}")


def _random_headers() -> dict:
    return {
        "User-Agent": random.choice(USER_AGENTS),
        "Accept-Language": "en-US,en;q=0.9",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    }


def fetch(url: str, retries: int = 3, backoff: float = 2.0) -> str:
    """
    GET *url* and return the response text.
    Retries up to *retries* times with exponential back-off.
    Raises FetchError on permanent failure.
    """
    for attempt in range(1, retries + 1):
        try:
            # Polite delay between every request
            time.sleep(random.uniform(MIN_DELAY, MAX_DELAY))

            resp = requests.get(url, headers=_random_headers(), timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            logger.debug("Fetched %s (attempt %d)", url, attempt)
            return resp.text

        except HTTPError as e:
            code = e.response.status_code
            if code == 404:
                raise FetchError(url, f"404 Not Found") from e
            if code in (429, 503):
                wait = backoff ** attempt
                logger.warning("Rate-limited (%d) on attempt %d – sleeping %.1fs", code, attempt, wait)
                time.sleep(wait)
                continue
            raise FetchError(url, f"HTTP {code}") from e

        except ReadTimeout:
            logger.warning("Timeout on attempt %d for %s", attempt, url)
            if attempt == retries:
                raise FetchError(url, "ReadTimeout after retries")

        except ConnectionError as e:
            logger.warning("ConnectionError on attempt %d for %s", attempt, url)
            if attempt == retries:
                raise FetchError(url, f"ConnectionError: {e}")

    raise FetchError(url, "Exhausted retries")