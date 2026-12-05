"""HTTP routers.

The server directory is added to ``sys.path`` so ``core`` and ``dependencies``
resolve whether the package is imported as ``server.routers`` or ``routers``.
"""
import os
import sys

SERVER_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if SERVER_DIR not in sys.path:
    sys.path.append(SERVER_DIR)
