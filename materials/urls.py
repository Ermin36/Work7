from rest_framework.routers import DefaultRouter
from django.urls import path

from .views import CourseViewSet, LessonCreateList, LessonDetail, LessonUpdate, LessonDelete, SubscriptionToggle, CoursePayment
from .apps import MaterialsConfig

app_name = MaterialsConfig.name

router = DefaultRouter()
router.register(r'courses', CourseViewSet, basename='courses')


urlpatterns = [
    path('lessons/', LessonCreateList.as_view(), name='lesson-list'),
    path('lessons/<int:pk>/', LessonDetail.as_view(), name='lesson-detail'),
    path('lessons/<int:pk>/update/', LessonUpdate.as_view(), name='lesson-update'),
    path('lessons/<int:pk>/delete/', LessonDelete.as_view(), name='lesson-delete'),
    path('subscriptions/', SubscriptionToggle.as_view(), name='subscription-toggle'),
    path('courses/<int:pk>/buy/', CoursePayment.as_view(), name='course-payment'),
]

urlpatterns += router.urls