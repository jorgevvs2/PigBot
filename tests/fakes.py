from dataclasses import dataclass, field
from datetime import UTC, date, datetime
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
    description: str = "Lançamento"
    saved_from: str | None = None
    created_at: datetime = datetime(2027, 1, 1, tzinfo=UTC)
    id: UUID = field(default_factory=uuid4)
