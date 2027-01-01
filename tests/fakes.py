from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal
from uuid import UUID, uuid4

from app.domain.enums import EntryKind


@dataclass
class FakeEntry:
    kind: EntryKind
    amount: Decimal
    start_month: date = date(2026, 12, 1)
    total_months: int | None = None
    paid_before: int = 0
    category: str = "Outras"
    payment_method: str | None = "Pix"
    person: str | None = None
    day: int = 5
    occurred_on: date | None = None
    id: UUID = field(default_factory=uuid4)
