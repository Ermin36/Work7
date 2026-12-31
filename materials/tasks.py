from celery import shared_task
from django.core.mail import send_mail
from django.utils import timezone
from django.conf import settings


@shared_task
def send_course_update_emails(course_id: int):
    """Рассылка писем подписчикам об обновлении курса.

    Запускается в фоне из контроллера обновления курса.
    """
    from .models import Course  # локальный импорт — защита от циклов

    course: Course | None = Course.objects.filter(pk=course_id).first()
    if not course:
        return f'Курс {course_id} не найден'

    subscribers = course.subscriptions.select_related('user')
    if not subscribers.exists():
        return f'У курса "{course.title}" нет подписчиков'

    sent_count = 0
    for subscription in subscribers:
        user = subscription.user
        send_mail(
            subject=f'Обновление курса: {course.title}',
            message=(
                f'Здравствуйте, {user.email}!\n\n'
                f'Материалы курса «{course.title}» были обновлены '
                f'{timezone.localtime(course.updated_at).strftime("%d.%m.%Y %H:%M")}.\n'
                f'Загляните и посмотрите, что нового: '
                f'{settings.SITE_URL}/lms/courses/{course.pk}/'
            ),
            from_email=settings.EMAIL_HOST_USER,
            recipient_list=[user.email],
            fail_silently=False,
        )
        sent_count += 1

    return f'Отправлено {sent_count} писем по курсу «{course.title}»'