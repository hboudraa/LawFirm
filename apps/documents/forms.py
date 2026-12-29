from django import forms
from django.urls import reverse
from django.utils import timezone

from apps.cases.models import Court
from apps.core.forms import StyledModelForm
from apps.core.uploads import validate_upload

from .models import CaseDocument, DocumentMovement, DocumentType, MovementKind
from .services import allowed_kinds


class _FileCheckMixin:
    def clean_file(self):
        f = self.cleaned_data.get("file")
        if f and hasattr(f, "content_type"):
            validate_upload(f)
        return f


class DocumentForm(_FileCheckMixin, StyledModelForm):
    class Meta:
        model = CaseDocument
        fields = ["client", "name", "document_type", "nature", "received_on", "expected_return_on", "file", "notes"]
        widgets = {"received_on": forms.DateInput(), "expected_return_on": forms.DateInput(),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, case_file, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["client"].queryset = case_file.clients.all()
        self.fields["document_type"].queryset = DocumentType.objects.filter(is_active=True)
        self.fields["received_on"].initial = timezone.localdate()

    def clean_received_on(self):
        d = self.cleaned_data["received_on"]
        if d > timezone.localdate():
            raise forms.ValidationError("تاريخ الاستلام لا يكون مستقبلياً.")
        return d

    def clean(self):
        cleaned = super().clean()
        exp, rec = cleaned.get("expected_return_on"), cleaned.get("received_on")
        if exp and rec and exp < rec:
            self.add_error("expected_return_on", "تاريخ الإرجاع المتوقع لا يسبق تاريخ الاستلام.")
        return cleaned


class DocumentEditForm(_FileCheckMixin, StyledModelForm):
    """لا تظهر هنا الطبيعة (أصلية/نسخة) ولا الحالة، حتى لا تُغيَّر خارج مسار الحركات."""

    class Meta:
        model = CaseDocument
        fields = ["name", "document_type", "expected_return_on", "file", "notes"]
        widgets = {"expected_return_on": forms.DateInput(), "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["document_type"].queryset = DocumentType.objects.filter(is_active=True)
        if self.instance.pk:
            self.fields["file"].widget.protected_url = reverse("documents:file", args=[self.instance.pk])


class MovementForm(StyledModelForm):
    class Meta:
        model = DocumentMovement
        fields = ["kind", "movement_date", "court", "notes"]
        widgets = {"movement_date": forms.DateInput()}

    def __init__(self, *args, document, **kwargs):
        super().__init__(*args, **kwargs)
        kinds = allowed_kinds(document)
        self.fields["kind"].choices = [(k.value, k.label) for k in MovementKind if k in kinds]
        self.fields["court"].queryset = Court.objects.filter(is_active=True)
        self.fields["court"].required = False
        self.fields["movement_date"].initial = timezone.localdate()
