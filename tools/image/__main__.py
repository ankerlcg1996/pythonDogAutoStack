from __future__ import annotations

import sys

from tools.image.capture import main as capture_main
from tools.image.match import main as match_main


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] in {"find", "find-image", "match", "aircv"}:
        del sys.argv[1]
        match_main()
    else:
        capture_main()
