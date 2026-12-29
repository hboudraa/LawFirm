from django import forms
from django.core.exceptions import FieldDoesNotExist
from django.db import models as db_models

from apps.core.storage import private_storage


class PrivateFileWidget(forms.ClearableFileInput):
    """عرض ملف مخزّن خاصاً دون استدعاء storage.url() الممنوع، مع رابط view محمية."""

    template_name = "includes/private_file_widget.html"
    protected_url = ""

    def is_initial(self, value):
        # ClearableFileInput الافتراضي يقرأ value.url، وهو ممنوع للتخزين الخاص.
        return bool(value and getattr(value, "name", None))

    def format_value(self, value):
        return value

    def get_context(self, name, value, attrs):
        context = super().get_context(name, value, attrs)
        context["widget"]["is_initial"] = bool(value)
        context["widget"]["initial_name"] = getattr(value, "name", "")
        context["widget"]["protected_url"] = self.protected_url
        context["widget"]["value"] = ""
        return context


class BootstrapFormMixin:
    """يضيف أصناف Bootstrap لكل الحقول، ويستبدل widgets الملفات الخاصة."""

    def _style_fields(self):
        self._replace_private_file_widgets()
        for field in self.fields.values():
            w = field.widget
            if isinstance(w, forms.CheckboxInput):
                w.attrs["class"] = (w.attrs.get("class", "") + " form-check-input").strip()
            elif isinstance(w, (forms.Select, forms.SelectMultiple)):
                w.attrs["class"] = (w.attrs.get("class", "") + " form-select").strip()
            elif isinstance(w, forms.FileInput):
                w.attrs["class"] = (w.attrs.get("class", "") + " form-control").strip()
            else:
                w.attrs["class"] = (w.attrs.get("class", "") + " form-control").strip()
            if isinstance(w, forms.DateInput):
                w.input_type = "date"
                w.format = "%Y-%m-%d"

    def _replace_private_file_widgets(self):
        model = getattr(getattr(self, "_meta", None), "model", None)
        if model is None:
            return
        for name, field in self.fields.items():
            if not isinstance(field, forms.FileField):
                continue
            try:
                model_field = model._meta.get_field(name)
            except FieldDoesNotExist:
                continue
            if not (isinstance(model_field, db_models.FileField) and model_field.storage is private_storage):
                continue
            widget = PrivateFileWidget(attrs=dict(field.widget.attrs))
            widget.is_required = field.required
            if isinstance(field.widget, PrivateFileWidget):
                widget.protected_url = field.widget.protected_url
            field.widget = widget


class StyledModelForm(BootstrapFormMixin, forms.ModelForm):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._style_fields()
