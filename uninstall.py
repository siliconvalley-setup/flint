#!/usr/bin/env python3
"""Remove what flint added. Equivalent to `install.py --uninstall`."""
import sys

import install

if __name__ == '__main__':
    sys.exit(install.main(['--uninstall']))
