from django import forms
from django.contrib.auth import get_user_model

from apps.cases.models import Court
from apps.core.forms import StyledModelForm

from .models import Hearing, HearingType

User = get_user_model()


class HearingForm(StyledModelForm):
    class Meta:
        model = Hearing
        fields = ["legal_case", "court", "hearing_date", "hearing_time", "room", "hearing_type", "lawyer", "outcome",
                  "is_postponed", "postponement_reason", "next_hearing_date", "notes"]
        widgets = {
            "hearing_date": forms.DateInput(), "next_hearing_date": forms.DateInput(),
            "hearing_time": forms.TimeInput(attrs={"type": "time"}, format="%H:%M"),
            "outcome": forms.Textarea(attrs={"rows": 3}), "notes": forms.Textarea(attrs={"rows": 2}),
        }

    def __init__(self, *args, legal_case=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.cases.models import LegalCase
        from apps.cases.selectors import visible_legal_cases

        self.legal_case = legal_case or getattr(self.instance, "legal_case_id", None) and self.instance.legal_case
        qs = visible_legal_cases(user) if user is not None else LegalCase.objects.none()
        if self.legal_case and getattr(self.legal_case, "pk", None):
            qs = (qs | LegalCase.objects.filter(pk=self.legal_case.pk)).distinct()
        self.fields["legal_case"].queryset = qs.order_by("-created_at")
        self.fields["legal_case"].label = "القضية"
        self.fields["court"].queryset = Court.objects.filter(is_active=True)
        self.fields["hearing_type"].queryset = HearingType.objects.filter(is_active=True)
        self.fields["lawyer"].queryset = User.objects.filter(is_active=True)
        if self.legal_case and getattr(self.legal_case, "pk", None):
            self.fields["court"].queryset = (self.fields["court"].queryset | Court.objects.filter(pk=self.legal_case.court_id)).distinct()
            self.fields["legal_case"].initial = self.legal_case.pk
            self.fields["legal_case"].required = False
            self.fields["legal_case"].widget = forms.HiddenInput()
        if self.instance._state.adding and self.legal_case and getattr(self.legal_case, "pk", None):
            self.fields["court"].initial = self.legal_case.court_id
            self.fields["lawyer"].initial = self.legal_case.case_file.lead_lawyer_id

    def clean(self):
        cleaned = super().clean()
        if self.legal_case and getattr(self.legal_case, "pk", None):
            cleaned["legal_case"] = self.legal_case
        return cleaned
