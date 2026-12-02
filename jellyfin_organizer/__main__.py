"""Module execution entrypoint (`python -m jellyfin_organizer`)."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
