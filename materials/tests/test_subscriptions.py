# materials/tests/test_subscriptions.py
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course, Subscription
from users.models import User


class SubscriptionTestCase(APITestCase):

    def setUp(self):
        self.user = User.objects.create(email='owner@example.com', password='test12345')
        self.other_user = User.objects.create(email='other@example.com', password='test12345')

        # курс чужого автора, чтобы не пересекаться с запретом подписки на свой курс
        self.course = Course.objects.create(
            title='Django', description='Курс про Django', author=self.other_user,
        )
        self.toggle_url = reverse('materials:subscription-toggle')
        self.course_detail_url = reverse('materials:courses-detail', kwargs={'pk': self.course.pk})

    def test_subscribe(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.toggle_url, {'course': self.course.pk})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], 'подписка добавлена')
        self.assertTrue(
            Subscription.objects.filter(user=self.user, course=self.course).exists()
        )

    def test_unsubscribe(self):
        Subscription.objects.create(user=self.user, course=self.course)
        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.toggle_url, {'course': self.course.pk})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['message'], 'подписка удалена')
        self.assertFalse(
            Subscription.objects.filter(user=self.user, course=self.course).exists()
        )

    def test_subscribe_nonexistent_course(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(self.toggle_url, {'course': 9999})

        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_cannot_subscribe(self):
        # force_authenticate не вызываем — запрос анонимный
        response = self.client.post(self.toggle_url, {'course': self.course.pk})

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_is_subscribed_flag_changes(self):
        self.client.force_authenticate(user=self.user)

        # до подписки признак false
        response = self.client.get(self.course_detail_url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertFalse(response.data['is_subscribed'])

        # подписались — признак стал true
        self.client.post(self.toggle_url, {'course': self.course.pk})
        response = self.client.get(self.course_detail_url)
        self.assertTrue(response.data['is_subscribed'])

        # отписались — снова false
        self.client.post(self.toggle_url, {'course': self.course.pk})
        response = self.client.get(self.course_detail_url)
        self.assertFalse(response.data['is_subscribed'])
