from django.contrib import admin

from .models import Task


@admin.register(Task)
class TaskAdmin(admin.ModelAdmin):
    list_display = (
        "title", "assignee", "case_file", "client",
        "priority", "status", "due_date", "is_overdue",
    )
    list_filter = ("priority", "status", "assignee", "due_date", "is_archived")
    search_fields = ("title", "description", "notes")
