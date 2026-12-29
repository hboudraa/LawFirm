from django.contrib.auth.signals import user_logged_in, user_logged_out, user_login_failed
from django.dispatch import receiver

from .models import Action
from .services import record


@receiver(user_logged_in)
def on_login(sender, request, user, **kwargs):
    record(request, Action.LOGIN, obj=user, user=user)


@receiver(user_logged_out)
def on_logout(sender, request, user, **kwargs):
    if user is not None:
        record(request, Action.LOGOUT, obj=user, user=user)


@receiver(user_login_failed)
def on_login_failed(sender, credentials, request=None, **kwargs):
    record(request, Action.LOGIN_FAILED, username=str(credentials.get("username", ""))[:150])
