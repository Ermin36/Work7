from rest_framework import serializers

from .models import Course, Lesson
from .validators import UrlValidator


class LessonSerializer(serializers.ModelSerializer):
    video_url = serializers.URLField(
        max_length=500,
        validators=[UrlValidator()],
    )
    class Meta:
        model = Lesson
        fields = ('title', 'preview', 'description', 'video_url', 'courses')

class CourseSerializer(serializers.ModelSerializer):
    lessons = LessonSerializer(many=True, read_only=True)
    lesson_count = serializers.SerializerMethodField()
    is_subscribed = serializers.SerializerMethodField()

    def get_is_subscribed(self, obj):
        user = self.context['request'].user
        return obj.subscriptions.filter(user=user).exists()

    def get_lesson_count(self, obj):
        return obj.lessons.count()

    class Meta:
        model = Course
        fields = ('title', 'image', 'description', 'lesson_count', 'lessons', 'is_subscribed')