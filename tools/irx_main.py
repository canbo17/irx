# Copyright (c) 2026 Ali Can Bakir. All rights reserved. Proprietary; see LICENSE.
"""Entry point of the compiled release (outside the package, like InSAR Studio's, so the package
folder is not put first on the module path)."""

from irx.cli import main

if __name__ == "__main__":
    main()
