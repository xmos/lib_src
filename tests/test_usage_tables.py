# Copyright 2026 XMOS LIMITED.
# This Software is subject to the terms of the XMOS Public Licence: Version 1.

"""Check the committed resource usage tables match their JSON references."""

import pytest

from utils import usage_tables as ut


REFERENCES = (
    (ut.MIPS_DIR, ut.MIPS_REFERENCE, ut.MIPS_TABLES),
    (ut.MEMORY_DIR, ut.MEMORY_REFERENCE, ut.MEMORY_RENDERERS),
)


@pytest.mark.parametrize("directory, reference, renderers", REFERENCES)
def test_committed_tables_match_reference(directory, reference, renderers):
    """The committed RST tables are rendered from the committed JSON."""
    tables, errors = ut.render_tables(ut.load_reference(reference), renderers)
    assert not errors, "\n".join(errors)
    committed = {path.name for path in directory.glob("*_table.rst")}
    assert committed == set(renderers)
    for name, text in tables.items():
        assert (directory / name).read_text(encoding="utf-8") == text, (
            f"{directory / name} does not match {reference.name}. Run the "
            "measurement tests with --update and commit the results."
        )
