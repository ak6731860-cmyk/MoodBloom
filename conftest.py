"""Test bootstrap: tests import config, which needs BOT_TOKEN."""
import os
os.environ.setdefault("BOT_TOKEN", "123456:TEST_TOKEN")
