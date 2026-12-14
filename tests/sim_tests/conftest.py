# Copyright 2023-2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.
from utils import usage_tables


def pytest_addoption(parser):
    usage_tables.add_update_option(parser)


class MipsReporter:
    """Collect MIPS measurements from all workers and write the tables."""

    def __init__(self, config):
        self.config = config
        self.measured = {}

    def pytest_runtest_logreport(self, report):
        if report.when == "call":
            for name, value in report.user_properties:
                if name == "src_mips":
                    suite, architecture, key, measured = value
                    self.measured.setdefault(suite, {}).setdefault(
                        architecture, {})[key] = measured

    def pytest_sessionfinish(self, session):
        if not self.measured:
            return
        reference = usage_tables.merge(
            usage_tables.load_reference(usage_tables.MIPS_REFERENCE),
            self.measured,
        )
        # Name the folder after the architectures, so CI stages don't clash.
        architectures = sorted(
            {arch for suite in self.measured.values() for arch in suite})
        directories = [usage_tables.MIPS_DIR / usage_tables.MEASURED
                       / "_".join(architectures)]
        if self.config.getoption("--update"):
            directories.append(usage_tables.MIPS_DIR)
        reporter = self.config.pluginmanager.get_plugin("terminalreporter")
        for directory in directories:
            errors = usage_tables.write_reference(
                directory, usage_tables.MIPS_REFERENCE.name, reference,
                usage_tables.MIPS_TABLES,
            )
            if reporter is not None:
                reporter.write_line(
                    f"Wrote MIPS reference and tables to {directory}")
                for error in errors:
                    reporter.write_line(f"Table not written: {error}")


def pytest_configure(config):
    if not hasattr(config, "workerinput"):
        config.pluginmanager.register(MipsReporter(config))
