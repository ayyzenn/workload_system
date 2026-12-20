"""Shared application constants (pagination, uploads, domain bounds)."""

DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 200

MAX_UPLOAD_BYTES = 15 * 1024 * 1024  # 15 MiB
XLSX_SUFFIXES = frozenset({".xlsx"})
# OOXML workbooks are ZIP archives; first two bytes are "PK".
XLSX_MAGIC = b"PK"

YEAR_MIN = 2000
YEAR_MAX = 2100

DEFAULT_WORKLOAD_SLOTS = 5
MAX_WORKLOAD_SLOTS = 12

IMPORT_MODES = frozenset({"best_effort", "strict"})
