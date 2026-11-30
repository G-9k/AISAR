"""pytest configuration.

The report header says which copy of currency_eval the tests imported, to catch an install that points
somewhere else (for example, an old editable install from another folder).
"""

from pathlib import Path


def pytest_report_header(config):
    import currency_eval

    return f"currency_eval loaded from: {Path(currency_eval.__file__).parent}"
