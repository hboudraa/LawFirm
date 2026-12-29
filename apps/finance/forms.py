from django import forms
from django.utils import timezone

from apps.cases.selectors import visible_case_files
from apps.core.forms import BootstrapFormMixin, StyledModelForm
from apps.core.rbac import OVERPAY

from .models import Expense, ExpenseCategory, FeeAgreement, PaymentMethod


class FeeAgreementForm(StyledModelForm):
    class Meta:
        model = FeeAgreement
        fields = ["case_file", "client", "agreed_amount", "agreed_on", "mandate_date", "due_on", "payment_method", "notes"]
        widgets = {"agreed_on": forms.DateInput(), "mandate_date": forms.DateInput(), "due_on": forms.DateInput(),
                   "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, case_file=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.case_file = case_file
        self.fields["payment_method"].queryset = PaymentMethod.objects.filter(is_active=True)
        if "case_file" in self.fields:
            self.fields["case_file"].queryset = visible_case_files(user) if user is not None else visible_case_files.__globals__.get("CaseFile").objects.none()
            self.fields["case_file"].label = "الملف"
            self.fields["case_file"].widget.attrs["data-clients-url-template"] = "/finance/files/__id__/clients/"
        if not self.instance._state.adding:
            del self.fields["client"]  # لا تغيّر الموكل بعد إنشاء الاتفاق
            if "case_file" in self.fields:
                del self.fields["case_file"]  # لا تغيّر الملف بعد إنشاء الاتفاق
        else:
            if case_file:
                self.fields["case_file"].initial = case_file.pk
                self.fields["case_file"].widget = forms.HiddenInput()
                self.fields["case_file"].required = False
                self.fields["client"].queryset = case_file.clients.all()
            else:
                from apps.cases.models import CaseFile
                from apps.clients.models import Client
                selected_file = None
                data = args[0] if args else None
                file_id = None
                if data and data.get("case_file"):
                    file_id = data.get("case_file")
                elif self.initial.get("case_file"):
                    file_id = self.initial.get("case_file")
                if file_id:
                    selected_file = CaseFile.objects.filter(pk=file_id).first()
                if selected_file:
                    self.fields["client"].queryset = selected_file.clients.all()
                else:
                    self.fields["client"].queryset = Client.objects.filter(case_files__in=visible_case_files(user)).distinct() if user is not None else Client.objects.none()
                self.fields["client"].required = True
                self.fields["case_file"].required = True
            self.fields["agreed_on"].initial = timezone.localdate()

    def clean(self):
        cleaned = super().clean()
        ag, due = cleaned.get("agreed_on"), cleaned.get("due_on")
        if ag and due and due < ag:
            self.add_error("due_on", "تاريخ الاستحقاق لا يسبق تاريخ الاتفاق.")
        case_file = self.case_file or cleaned.get("case_file")
        client = cleaned.get("client")
        if case_file and client and not case_file.clients.filter(pk=client.pk).exists():
            self.add_error("client", "الموكل المختار غير مرتبط بهذا الملف.")
        return cleaned


class PaymentForm(BootstrapFormMixin, forms.Form):
    amount = forms.DecimalField(label="المبلغ", max_digits=14, decimal_places=2, min_value=0.01)
    paid_on = forms.DateField(label="تاريخ الدفع", widget=forms.DateInput())
    method = forms.ModelChoiceField(label="طريقة الدفع", queryset=PaymentMethod.objects.none())
    reference = forms.CharField(label="مرجع العملية", max_length=100, required=False)
    notes = forms.CharField(label="ملاحظات", max_length=255, required=False)
    allow_overpay = forms.BooleanField(label="تجاوز المتبقي (بإذن المدير)", required=False)
    overpay_reason = forms.CharField(label="سبب التجاوز", max_length=255, required=False)

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["method"].queryset = PaymentMethod.objects.filter(is_active=True)
        self.fields["paid_on"].initial = timezone.localdate()
        self.can_overpay = user.has_app_perm(OVERPAY)
        if not self.can_overpay:
            del self.fields["allow_overpay"], self.fields["overpay_reason"]
        self._style_fields()

    def clean_paid_on(self):
        d = self.cleaned_data["paid_on"]
        if d > timezone.localdate():
            raise forms.ValidationError("لا يمكن تسجيل دفعة بتاريخ مستقبلي.")
        return d


class ReasonForm(BootstrapFormMixin, forms.Form):
    reason = forms.CharField(label="السبب", max_length=255)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()


class ExpenseForm(StyledModelForm):
    class Meta:
        model = Expense
        fields = ["category", "amount", "expense_date", "description", "case_file", "method", "reference", "notes"]
        widgets = {"expense_date": forms.DateInput(), "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["category"].queryset = ExpenseCategory.objects.filter(is_active=True)
        self.fields["method"].queryset = PaymentMethod.objects.filter(is_active=True)
        self.fields["case_file"].queryset = visible_case_files(user)
        self.fields["expense_date"].initial = timezone.localdate()

    def clean_expense_date(self):
        d = self.cleaned_data["expense_date"]
        if d > timezone.localdate():
            raise forms.ValidationError("لا يمكن تسجيل مصروف بتاريخ مستقبلي.")
        return d


class ReportFilterForm(BootstrapFormMixin, forms.Form):
    date_from = forms.DateField(label="من", required=False, widget=forms.DateInput())
    date_to = forms.DateField(label="إلى", required=False, widget=forms.DateInput())

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()

    def clean(self):
        cleaned = super().clean()
        a, b = cleaned.get("date_from"), cleaned.get("date_to")
        if a and b and b < a:
            self.add_error("date_to", "نهاية الفترة قبل بدايتها.")
        return cleaned
