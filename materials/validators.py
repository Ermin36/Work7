from urllib.parse import urlparse

from django.core.exceptions import ValidationError
from django.utils.deconstruct import deconstructible
from django.utils.translation import gettext_lazy as _

YOUTUBE_DOMAINS = ('youtube.com', 'youtu.be', 'www.youtube.com')


@deconstructible
class UrlValidator:
    message = _('Доступны ссылки только на видео с youtube.')

    def __init__(self, message=None):
        if message is not None:
            self.message = message

    def __call__(self, value: str):
        try:
            parsed = urlparse(value)
            domain = parsed.netloc.lower().split(':')[0]
        except Exception:
            raise ValidationError('Ссылка некорректна: %s' % value)

        if domain not in YOUTUBE_DOMAINS:
            raise ValidationError(self.message)