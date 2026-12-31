from celery import shared_task
from django.utils import timezone
from datetime import timedelta
from django.contrib.auth import get_user_model



@shared_task
def block_inactive_users():
    """Блокирует пользователей, не заходивших более месяца."""
    month_ago = timezone.now() - timedelta(days=30)
    blocked = get_user_model().objects.filter(
        last_login__lt=month_ago,
        is_active=True,
        is_superuser=False,
        is_staff=False,
    ).update(is_active=False)
    return f'Заблокировано пользователей: {blocked}'