# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
from utils import usage_tables


def pytest_addoption(parser):
    usage_tables.add_update_option(parser)
