"""`python -m marmalade` is the same as the `marmalade` command."""
import sys

from .cli import main

sys.exit(main())
