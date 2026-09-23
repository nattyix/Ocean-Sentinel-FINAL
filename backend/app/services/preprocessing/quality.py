"""Data-quality report generation.

Produces the checks consumed by GET /api/v1/health/data — kept as plain
dataclasses here (not the Pydantic schema) so this module has no FastAPI
dependency and stays trivially unit-testable; the API layer converts to
`DataQualityReport` at the boundary.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from app.services.preprocessing.outliers import PlausibleRange, flag_out_of_range

Record = dict[str, Any]


@dataclass(frozen=True)
class CheckResult:
    check_name: str
    passed: bool
    detail: str


@dataclass(frozen=True)
class QualityReport:
    pillar: str
    checks: list[CheckResult]
    generated_at: datetime

    @property
    def all_passed(self) -> bool:
        return all(c.passed for c in self.checks)


def check_non_empty(records: list[Record]) -> CheckResult:
    passed = len(records) > 0
    return CheckResult("non_empty", passed, f"{len(records)} records")


def check_no_duplicate_keys(
    records: list[Record], key_fields: tuple[str, ...] = ("station_id", "timestamp")
) -> CheckResult:
    keys = [tuple(r.get(f) for f in key_fields) for r in records]
    duplicate_count = len(keys) - len(set(keys))
    return CheckResult(
        "no_duplicate_keys", duplicate_count == 0, f"{duplicate_count} duplicate keys found"
    )


def check_within_plausible_range(
    records: list[Record], ranges: tuple[PlausibleRange, ...]
) -> CheckResult:
    flagged = flag_out_of_range(records, ranges)
    return CheckResult(
        "within_plausible_range",
        len(flagged) == 0,
        f"{len(flagged)} of {len(records)} records had at least one out-of-range field",
    )


def check_required_fields_present(records: list[Record], required: tuple[str, ...]) -> CheckResult:
    missing_count = sum(1 for r in records for f in required if r.get(f) is None)
    return CheckResult(
        "required_fields_present",
        missing_count == 0,
        f"{missing_count} missing required-field values across {len(records)} records",
    )


def build_report(pillar: str, checks: list[CheckResult]) -> QualityReport:
    return QualityReport(pillar=pillar, checks=checks, generated_at=datetime.now(UTC))
