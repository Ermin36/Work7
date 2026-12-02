# materials/tests/test_lessons.py
from django.contrib.auth.models import Group
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APITestCase

from materials.models import Course, Lesson
from users.models import User


class LessonCRUDTestCase(APITestCase):

    def setUp(self):
        # пользователи с разными правами
        self.owner = User.objects.create(email='owner@example.com', password='test12345')
        self.stranger = User.objects.create(email='stranger@example.com', password='test12345')
        self.moderator = User.objects.create(email='moder@example.com', password='test12345')
        moderator_group, _ = Group.objects.get_or_create(name='Модераторы')
        self.moderator.groups.add(moderator_group)

        self.course = Course.objects.create(
            title='Django', description='Курс про Django', author=self.owner,
        )
        self.lesson = Lesson.objects.create(
            title='Введение',
            description='Первый урок',
            video_url='https://www.youtube.com/watch?v=abc123',
            author=self.owner,
            courses=self.course,
        )

        self.list_url = reverse('materials:lesson-list')
        self.detail_url = reverse('materials:lesson-detail', kwargs={'pk': self.lesson.pk})
        self.update_url = reverse('materials:lesson-update', kwargs={'pk': self.lesson.pk})
        self.delete_url = reverse('materials:lesson-delete', kwargs={'pk': self.lesson.pk})

    def _create_foreign_lesson(self, title):
        """Создаёт урок от имени постороннего пользователя."""
        return Lesson.objects.create(
            title=title,
            description='Чужой урок',
            video_url='https://youtu.be/x',
            author=self.stranger,
            courses=self.course,
        )

    # ---------- Чтение ----------

    def test_list_shows_only_own_lessons(self):
        self._create_foreign_lesson('Чужой урок')
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        titles = {item['title'] for item in response.data['results']}
        self.assertIn('Введение', titles)
        self.assertNotIn('Чужой урок', titles)

    def test_moderator_sees_all_lessons(self):
        self._create_foreign_lesson('Чужой урок')
        self.client.force_authenticate(user=self.moderator)

        response = self.client.get(self.list_url)

        titles = {item['title'] for item in response.data['results']}
        self.assertIn('Введение', titles)
        self.assertIn('Чужой урок', titles)

    def test_retrieve_own_lesson(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(self.detail_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data['title'], self.lesson.title)

    def test_retrieve_foreign_lesson_returns_404(self):
        foreign = self._create_foreign_lesson('Чужой урок')
        self.client.force_authenticate(user=self.owner)

        response = self.client.get(
            reverse('materials:lesson-detail', kwargs={'pk': foreign.pk})
        )

        # queryset отфильтрован по автору — чужой урок не найдётся
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_anonymous_cannot_read(self):
        response = self.client.get(self.list_url)

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)

    # ---------- Создание ----------

    def test_create_lesson(self):
        payload = {
            'title': 'Новый урок',
            'description': 'Описание',
            'video_url': 'https://youtu.be/new',
            'courses': self.course.pk,
        }
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(self.list_url, payload)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        lesson = Lesson.objects.get(title='Новый урок')
        # автор подставлен из perform_create, а не из тела запроса
        self.assertEqual(lesson.author, self.owner)

    def test_create_lesson_with_youtube_url_is_allowed(self):
        payload = {
            'title': 'YouTube-урок',
            'description': 'Описание',
            'video_url': 'https://www.youtube.com/watch?v=x',
            'courses': self.course.pk,
        }
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(self.list_url, payload)

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_create_lesson_with_non_youtube_url_is_rejected(self):
        payload = {
            'title': 'Vimeo-урок',
            'description': 'Описание',
            'video_url': 'https://vimeo.com/123',
            'courses': self.course.pk,
        }
        self.client.force_authenticate(user=self.owner)

        response = self.client.post(self.list_url, payload)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(Lesson.objects.filter(title='Vimeo-урок').exists())

    # ---------- Изменение ----------

    def test_update_own_lesson(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.patch(self.update_url, {'title': 'Обновлено'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, 'Обновлено')

    def test_moderator_can_update_foreign_lesson(self):
        self.client.force_authenticate(user=self.moderator)

        response = self.client.patch(self.update_url, {'title': 'Правка модератора'})

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, 'Правка модератора')

    def test_stranger_cannot_update_foreign_lesson(self):
        self.client.force_authenticate(user=self.stranger)

        response = self.client.patch(self.update_url, {'title': 'Взлом'})

        # доступ режет permission-класс: код зависит от его реализации
        self.assertIn(response.status_code,
                      (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
        self.lesson.refresh_from_db()
        self.assertEqual(self.lesson.title, 'Введение')

    # ---------- Удаление ----------

    def test_delete_own_lesson(self):
        self.client.force_authenticate(user=self.owner)

        response = self.client.delete(self.delete_url)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertFalse(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_moderator_cannot_delete_lesson(self):
        self.client.force_authenticate(user=self.moderator)

        response = self.client.delete(self.delete_url)

        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())

    def test_stranger_cannot_delete_foreign_lesson(self):
        self.client.force_authenticate(user=self.stranger)

        response = self.client.delete(self.delete_url)

        self.assertIn(response.status_code,
                      (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND))
        self.assertTrue(Lesson.objects.filter(pk=self.lesson.pk).exists())
