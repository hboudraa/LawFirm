from django import forms
from django.contrib.auth import get_user_model

from apps.clients.models import Client
from apps.core.forms import StyledModelForm
from apps.core.uploads import validate_upload

from .models import CaseEvent, CaseFile, CaseParty, CaseStage, CaseType, Court, Judgment, LegalCase, PartySide

User = get_user_model()


class CaseFileForm(StyledModelForm):
    clients = forms.ModelMultipleChoiceField(
        label="الموكلون", queryset=Client.objects.none(), widget=forms.SelectMultiple(attrs={"size": 6}),
    )

    class Meta:
        model = CaseFile
        fields = ["opened_on", "status", "clients", "lead_lawyer", "assistant", "is_confidential", "notes"]
        widgets = {"opened_on": forms.DateInput(), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.clients.selectors import visible_clients

        qs = visible_clients(user) if user is not None else Client.objects.filter(is_archived=False)
        if not self.instance._state.adding:  # لا نفقد موكلاً مرتبطاً غير ظاهر للمستخدم
            qs = qs | self.instance.clients.all()
        self.fields["clients"].queryset = qs.distinct().order_by("last_name", "org_name")
        active_users = User.objects.filter(is_active=True)
        self.fields["lead_lawyer"].queryset = active_users
        self.fields["assistant"].queryset = active_users


class LegalCaseForm(StyledModelForm):
    class Meta:
        model = LegalCase
        fields = ["court", "case_number", "case_type", "stage", "subject", "first_hearing_date", "notes"]
        widgets = {"first_hearing_date": forms.DateInput(), "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["court"].queryset = Court.objects.filter(is_active=True)
        self.fields["case_type"].queryset = CaseType.objects.filter(is_active=True)
        self.fields["stage"].queryset = CaseStage.objects.filter(is_active=True)


class CasePartyForm(StyledModelForm):
    class Meta:
        model = CaseParty
        fields = ["side", "name", "capacity", "birth_date", "birth_place", "is_detained",
                  "linked_client", "mandate_date", "notes"]
        widgets = {"birth_date": forms.DateInput(), "mandate_date": forms.DateInput(),
                   "notes": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, case_file=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        qs = case_file.clients.all() if case_file is not None else Client.objects.none()
        self.fields["linked_client"].queryset = qs
        self.fields["linked_client"].required = False

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("side") == PartySide.OPPONENT:
            cleaned["linked_client"] = None
            cleaned["mandate_date"] = None
        return cleaned


class CaseEventForm(StyledModelForm):
    class Meta:
        model = CaseEvent
        fields = ["kind", "event_date", "reason", "details"]
        widgets = {"event_date": forms.DateInput(), "details": forms.Textarea(attrs={"rows": 3})}


class JudgmentForm(StyledModelForm):
    class Meta:
        model = Judgment
        fields = ["index_number", "judgment_date", "is_delivered", "executory_copy_delivered",
                  "ruling_text", "file", "notes"]
        widgets = {"judgment_date": forms.DateInput(), "ruling_text": forms.Textarea(attrs={"rows": 4}),
                   "notes": forms.Textarea(attrs={"rows": 3})}

    def clean_file(self):
        f = self.cleaned_data.get("file")
        if f and hasattr(f, "content_type"):  # ملف جديد مرفوع فقط
            validate_upload(f)
        return f

