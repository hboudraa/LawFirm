from django import forms
from django.urls import reverse

from apps.core.forms import StyledModelForm

from .models import LawyerProfile, OfficeSettings

MAX_IMAGE_BYTES = 2 * 1024 * 1024
ALLOWED_FORMATS = {"JPEG", "PNG", "WEBP"}


def _check_image(f, label):
    if f and hasattr(f, "size"):
        if f.size > MAX_IMAGE_BYTES:
            raise forms.ValidationError("حجم الصورة يجب ألا يتجاوز 2 ميغابايت.")
        fmt = getattr(getattr(f, "image", None), "format", None)
        if fmt and fmt not in ALLOWED_FORMATS:
            raise forms.ValidationError("الصيغ المسموحة: JPEG وPNG وWEBP.")
    return f


class OfficeSettingsForm(StyledModelForm):
    class Meta:
        model = OfficeSettings
        exclude = ["updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["logo"].widget.protected_url = reverse("lawyers:logo")

    def clean_logo(self):
        return _check_image(self.cleaned_data.get("logo"), "الشعار")


class LawyerProfileForm(StyledModelForm):
    class Meta:
        model = LawyerProfile
        exclude = ["updated_at"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["photo"].widget.protected_url = reverse("lawyers:photo")

    def clean_photo(self):
        return _check_image(self.cleaned_data.get("photo"), "الصورة")
