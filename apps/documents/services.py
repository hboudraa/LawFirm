from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.models import SequenceCounter

from .models import CaseDocument, DocStatus, DocumentMovement, MovementKind

# الانتقالات المسموحة: الحالة الحالية -> {الحركة: الحالة الجديدة}
TRANSITIONS = {
    DocStatus.AT_OFFICE: {
        MovementKind.SUBMITTED_COURT: DocStatus.AT_COURT,
        MovementKind.RETURNED_CLIENT: DocStatus.RETURNED,
    },
    DocStatus.AT_COURT: {MovementKind.RETRIEVED_COURT: DocStatus.AT_OFFICE},
    DocStatus.RETURNED: {},
}

RECEIPT_PREFIX = {MovementKind.RECEIVED: ("doc_in", "RD"), MovementKind.RETURNED_CLIENT: ("doc_out", "RR")}


def allowed_kinds(document):
    return list(TRANSITIONS[document.status])


def _receipt_number(kind, year):
    name, prefix = RECEIPT_PREFIX[kind]
    return f"{prefix}-{year}-{SequenceCounter.next_value(name, year):04d}"


@transaction.atomic
def create_document(document, user):
    """يحفظ الوثيقة ويسجل حركة الاستلام مع رقم وصل متسلسل."""
    document.created_by = user
    document.received_by = user
    document.status = DocStatus.AT_OFFICE
    document.save()
    DocumentMovement.objects.create(
        document=document, kind=MovementKind.RECEIVED, movement_date=document.received_on, recorded_by=user,
        receipt_number=_receipt_number(MovementKind.RECEIVED, document.received_on.year),
    )
    return document


@transaction.atomic
def register_movement(document, kind, movement_date, user, notes="", court=None):
    document = CaseDocument.objects.select_for_update().get(pk=document.pk)  # يمنع حركتين متزامنتين
    next_status = TRANSITIONS[document.status].get(kind)
    if next_status is None:
        raise ValidationError("هذه الحركة غير مسموحة في الحالة الحالية للوثيقة.")
    if movement_date > timezone.localdate():
        raise ValidationError("لا يمكن تسجيل حركة بتاريخ مستقبلي.")
    last = document.movements.order_by("-movement_date", "-created_at").first()
    if last and movement_date < last.movement_date:
        raise ValidationError("تاريخ الحركة لا يسبق تاريخ الحركة السابقة.")
    receipt = _receipt_number(kind, movement_date.year) if kind in RECEIPT_PREFIX else ""
    movement = DocumentMovement.objects.create(
        document=document, kind=kind, movement_date=movement_date, recorded_by=user,
        notes=notes, court=court, receipt_number=receipt,
    )
    document.status = next_status
    document.save(update_fields=["status", "updated_at"])
    return movement
