"""أدوات مشتركة للاختبارات."""
from django.contrib.auth import get_user_model

from apps.accounts.models import Role
from apps.cases.models import CaseFile, CaseParty, CaseStage, CaseType, Court, LegalCase
from apps.clients.models import Client, ClientType

User = get_user_model()
PASSWORD = "Str0ng-pass-123"


def make_user(username, role_code=None, **extra):
    role = Role.objects.get(code=role_code) if role_code else None
    return User.objects.create_user(username, password=PASSWORD, role=role, **extra)


def make_client(first="أحمد", last="بن علي", **extra):
    return Client.objects.create(client_type=ClientType.MALE, first_name=first, last_name=last, **extra)


def make_case_file(client=None, **extra):
    f = CaseFile.objects.create(**extra)
    f.clients.add(client or make_client())
    return f


def make_legal_case(case_file, case_number="123/26"):
    court, _ = Court.objects.get_or_create(name="محكمة الاختبار")
    return LegalCase.objects.create(
        case_file=case_file, court=court, case_number=case_number,
        case_type=CaseType.objects.first(), stage=CaseStage.objects.first(), subject="موضوع تجريبي",
    )


def make_party(legal_case, side="opponent", name="خصم تجريبي", capacity="defendant"):
    return CaseParty.objects.create(legal_case=legal_case, side=side, name=name, capacity=capacity)


def make_hearing(legal_case, days=1, **extra):
    from datetime import timedelta

    from django.utils import timezone

    from apps.hearings.models import Hearing

    return Hearing.objects.create(
        legal_case=legal_case, court=legal_case.court,
        hearing_date=timezone.localdate() + timedelta(days=days), **extra,
    )


def make_document(case_file, user=None, nature="original", received_days_ago=0, **extra):
    from datetime import timedelta

    from django.utils import timezone

    from apps.documents import services
    from apps.documents.models import CaseDocument

    user = user or make_user(f"doc-{CaseDocument.objects.count()}-{case_file.pk.hex[:4]}", "lead_lawyer")
    doc = CaseDocument(
        case_file=case_file, client=case_file.clients.first(), name=extra.pop("name", "عقد ملكية"),
        nature=nature, received_on=timezone.localdate() - timedelta(days=received_days_ago), **extra,
    )
    return services.create_document(doc, user)


def make_agreement(case_file, amount="10000.00", **extra):
    from decimal import Decimal

    from django.utils import timezone

    from apps.finance.models import FeeAgreement

    return FeeAgreement.objects.create(
        case_file=case_file, client=extra.pop("client", None) or case_file.clients.first(),
        agreed_amount=Decimal(amount), agreed_on=extra.pop("agreed_on", timezone.localdate()), **extra,
    )


def make_payment(agreement, amount="1000.00", user=None, **extra):
    from decimal import Decimal

    from django.utils import timezone

    from apps.finance import services
    from apps.finance.models import PaymentMethod

    user = user or make_user(f"pay-{agreement.pk.hex[:6]}-{Decimal(amount)}", "accountant")
    return services.register_payment(
        agreement, Decimal(amount), extra.pop("paid_on", timezone.localdate()),
        extra.pop("method", None) or PaymentMethod.objects.first(), user, **extra,
    )


def make_task(assignee, title="مهمة تجريبية", days=None, **extra):
    from datetime import timedelta

    from django.utils import timezone

    from apps.tasks.models import Task

    if days is not None:
        extra["due_date"] = timezone.localdate() + timedelta(days=days)
    return Task.objects.create(title=title, assignee=assignee, created_by=extra.pop("created_by", assignee), **extra)
