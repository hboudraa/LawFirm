from django import forms
from django.contrib.auth import get_user_model

from apps.cases.selectors import visible_case_files
from apps.clients.selectors import visible_clients
from apps.core.forms import StyledModelForm

from .models import Task

User = get_user_model()


class TaskForm(StyledModelForm):
    class Meta:
        model = Task
        fields = ["title", "description", "case_file", "client", "assignee", "start_date", "due_date", "priority", "notes"]
        widgets = {"start_date": forms.DateInput(), "due_date": forms.DateInput(),
                   "description": forms.Textarea(attrs={"rows": 3}), "notes": forms.Textarea(attrs={"rows": 2})}

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        from apps.cases.models import CaseFile
        from apps.clients.models import Client

        files, clients = visible_case_files(user), visible_clients(user)
        if not self.instance._state.adding:  # لا نفقد ربطاً قائماً حتى لو لم يعد ظاهراً للمحرِّر
            if self.instance.case_file_id:
                files = files | CaseFile.objects.filter(pk=self.instance.case_file_id)
            if self.instance.client_id:
                clients = clients | Client.objects.filter(pk=self.instance.client_id)
        self.fields["case_file"].queryset = files.distinct()
        self.fields["client"].queryset = clients.distinct()
        self.fields["assignee"].queryset = User.objects.filter(is_active=True)
        if self.instance._state.adding:
            self.fields["assignee"].initial = user.pk
