from django import forms

from apps.core.forms import StyledModelForm

from . import geo as dz_geo
from .models import Client


class ClientForm(StyledModelForm):
    class Meta:
        model = Client
        exclude = ["number", "is_archived", "created_at", "updated_at", "created_by"]
        widgets = {
            "birth_date": forms.DateInput(),
            "id_doc_issued_on": forms.DateInput(),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Order address fields logically.
        order = ["client_type", "last_name", "first_name", "birth_date", "birth_place", "father_name", "mother_name",
                 "id_doc_type", "id_doc_number", "id_doc_issued_on",
                 "wilaya", "daira", "commune", "address",
                 "phone_landline", "mobile_1", "mobile_2", "mobile_3", "email",
                 "org_name", "legal_form", "commercial_register", "tax_id", "head_office", "legal_representative", "notes"]
        self.order_fields([f for f in order if f in self.fields])

        self.fields["wilaya"].widget = forms.Select()
        self.fields["wilaya"].choices = dz_geo.wilaya_choices()
        self.fields["wilaya"].required = False

        self.fields["daira"].widget = forms.Select()
        self.fields["daira"].required = False
        self.fields["commune"].widget = forms.Select()
        self.fields["commune"].required = False

        wilaya_code = self._current_wilaya_code()
        daira_code = self._current_daira_code()
        # قبل اختيار الولاية تُعرض كل الخيارات الصحيحة، وبعدها تُصفَّى حسب الولاية/الدائرة.
        self.fields["daira"].choices = dz_geo.daira_choices(wilaya_code)
        # If daira selected, limit communes to daira; else all communes of wilaya (or all).
        if daira_code:
            self.fields["commune"].choices = dz_geo.commune_choices("", daira_code=daira_code)
        else:
            self.fields["commune"].choices = dz_geo.commune_choices(wilaya_code)

        self.fields["wilaya"].widget.attrs.update(
            {"data-geo": "wilaya", "id": "id_wilaya", "data-geo-url": "/clients/geo/wilaya/"}
        )
        self.fields["daira"].widget.attrs.update({"data-geo": "daira", "id": "id_daira", "data-geo-url": "/clients/geo/wilaya/"})
        self.fields["commune"].widget.attrs.update({"data-geo": "commune", "id": "id_commune"})

    def _current_wilaya_code(self) -> str:
        if self.is_bound:
            return (self.data.get(self.add_prefix("wilaya")) or "").strip()
        if self.instance and self.instance.pk:
            return (self.instance.wilaya or "").strip()
        initial = self.initial.get("wilaya")
        return (str(initial).strip() if initial else "")

    def _current_daira_code(self) -> str:
        if self.is_bound:
            return (self.data.get(self.add_prefix("daira")) or "").strip()
        if self.instance and self.instance.pk:
            return (self.instance.daira or "").strip()
        initial = self.initial.get("daira")
        return (str(initial).strip() if initial else "")

    def clean(self):
        cleaned = super().clean()
        wilaya = (cleaned.get("wilaya") or "").strip()
        daira = (cleaned.get("daira") or "").strip()
        commune = (cleaned.get("commune") or "").strip()

        daira_obj = None
        if daira:
            daira_obj = dz_geo.geo.get_daira(daira)
            if not daira_obj:
                self.add_error("daira", "الدائرة المختارة غير صحيحة.")
            elif wilaya and daira_obj.wilaya_code != wilaya:
                self.add_error("daira", "الدائرة لا تتبع الولاية المختارة.")

        if commune:
            commune_obj = dz_geo.geo.get_commune(commune)
            if not commune_obj:
                self.add_error("commune", "البلدية المختارة غير صحيحة.")
            elif wilaya and commune_obj.wilaya_code != wilaya:
                self.add_error("commune", "البلدية لا تتبع الولاية المختارة.")
            elif daira_obj and commune_obj.daira_code != daira_obj.code:
                self.add_error("commune", "البلدية لا تتبع الدائرة المختارة.")

        cleaned["wilaya"] = wilaya
        cleaned["daira"] = daira
        cleaned["commune"] = commune
        return cleaned
