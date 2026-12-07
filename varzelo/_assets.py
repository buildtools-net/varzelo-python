"""
The hosted Varzelo script this SDK release loads, pinned by version and
Subresource Integrity. The browser refuses the file if a single byte differs
from SCRIPT_INTEGRITY, wherever it is served from: a tampered file or a
compromised host cannot run on your site. Updated only by an SDK release.
"""

SCRIPT_VERSION = "0.1.0"
SCRIPT_INTEGRITY = (
    "sha384-rW62irTXnY0dVzybtKJDyeGRkHZ0z1+hSaORppwt1/sSwKjq1M1DuD5VGV5TmhtQ"
)
SCRIPT_BASE = "https://js.buildtools.net/varzelo/v1"


def script_url(base: str = SCRIPT_BASE) -> str:
    return f"{base.rstrip('/')}/varzelo-{SCRIPT_VERSION}.js"
