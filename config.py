"""Configuration for the Dewu Scraper. Everything can be set with an environment
variable.

    PORT         port the API listens on (default 8000)
    DEWU_PROXY   your rotating datacenter proxy, e.g. http://user:pass@host:port.
                 Dewu Scraper needs a rotating datacenter proxy: Dewu gives one
                 IP a captcha for 10 minutes after 70 to 119 searches or category
                 lists in a row, so the scraper takes a fresh connection, and with
                 it a fresh IP, every 50 of them.

Everything else below is a plain constant with a working default.
"""
import os

PORT = int(os.environ.get("PORT", "8000"))

DEWU_PROXY = os.environ.get("DEWU_PROXY") or None


# ---- what the code reads off config: defaults for a direct run ----
DEWU_DEFAULT_LANGUAGE = 'en'
DEWU_EXIT = DEWU_PROXY      # the exit every session leaves through: your proxy, or direct
DEWU_LIST_CALLS_PER_SESSION = 50
MAX_RETRIES = 3
RETRY_BACKOFF = 2
