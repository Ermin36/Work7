from rest_framework import viewsets, generics, response, status, views
from django.shortcuts import get_object_or_404
from rest_framework.response import Response
from django.db.models import Exists, OuterRef
from django.utils import timezone
from datetime import timedelta

from .models import Lesson, Course, Subscription
from users.models import Payments
from .pagination import CoursePagination, LessonPagination
from .serializers import CourseSerializer, LessonSerializer
from .permissions import IsOwnerOrModeratorReadOnly
from .tasks import send_course_update_emails

UPDATE_NOTIFICATION_INTERVAL = timedelta(hours=4)

from .services import (
    StripeAPIError,
    create_checkout_session,
    create_stripe_price,
    create_stripe_product,
)

# Create your views here.
#Courses
class CourseViewSet(viewsets.GenericViewSet):
    queryset = Course.objects.all()
    permission_classes = [IsOwnerOrModeratorReadOnly]
    pagination_class = CoursePagination
    serializer_class = CourseSerializer

    def _maybe_notify(self, course):
        """Рассылка подписчикам, если курс не обновлялся более 4 часов."""
        if timezone.now() - course.updated_at >= UPDATE_NOTIFICATION_INTERVAL:
            send_course_update_emails.delay(course.pk)

    def list(self, request):
        user = request.user
        queryset = Course.objects.annotate(
            is_subscribed=Exists(
                Subscription.objects.filter(course=OuterRef('pk'), user=user)
            )
        )
        if not (user.groups.filter(name='Модераторы').exists() or user.is_superuser):
            queryset = queryset.filter(author=user)

        serializer = CourseSerializer(
            self.paginate_queryset(queryset),
            many=True,
            context={'request': request},
        )
        return self.get_paginated_response(serializer.data)

    def create(self, request):
        serializer = CourseSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save(author=request.user)
        return response.Response(serializer.data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, pk=None):
        course = get_object_or_404(Course, pk=pk)  # см. ниже, а пока оставь get_object_or_404
        serializer = self.get_serializer(course)
        return response.Response(serializer.data)

    def update(self, request, pk=None):
        course = get_object_or_404(Course, pk=pk)
        serializer = self.get_serializer(course, data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self._maybe_notify(course)
        return response.Response(serializer.data)

    def partial_update(self, request, pk=None):
        course = get_object_or_404(Course, pk=pk)
        serializer = self.get_serializer(course, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        self._maybe_notify(course)
        return response.Response(serializer.data)

    def destroy(self, request, pk=None):
        course = get_object_or_404(Course, pk=pk)
        course.delete()
        return response.Response(status=status.HTTP_204_NO_CONTENT)


#Lessons
class LessonCreateList(generics.ListCreateAPIView):

    serializer_class = LessonSerializer
    pagination_class = LessonPagination
    permission_classes = [IsOwnerOrModeratorReadOnly]

    def get_queryset(self):
        user = self.request.user
        if user.groups.filter(name='Модераторы').exists() or user.is_superuser:
            return Lesson.objects.all()
        return Lesson.objects.filter(author=user)

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

class LessonDetail(generics.RetrieveAPIView):

    serializer_class = LessonSerializer
    permission_classes = [IsOwnerOrModeratorReadOnly]

    def get_queryset(self):
        if getattr(self, 'swagger_fake_view', False):
            return Lesson.objects.all()

        user = self.request.user
        if user.groups.filter(name='Модераторы').exists() or user.is_superuser:
            return Lesson.objects.all()
        return Lesson.objects.filter(author=user)

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs['pk'])
        self.check_object_permissions(self.request, obj)   # ← добавить
        return obj

class LessonUpdate(generics.UpdateAPIView):

    serializer_class = LessonSerializer
    permission_classes = [IsOwnerOrModeratorReadOnly]

    def get_queryset(self):
        return Lesson.objects.all()

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs['pk'])
        self.check_object_permissions(self.request, obj)   # ← добавить
        return obj

class LessonDelete(generics.DestroyAPIView):

    serializer_class = LessonSerializer
    permission_classes = [IsOwnerOrModeratorReadOnly]

    def get_queryset(self):
        return Lesson.objects.all()

    def get_object(self):
        obj = get_object_or_404(self.get_queryset(), pk=self.kwargs['pk'])
        self.check_object_permissions(self.request, obj)   # ← добавить
        return obj


#Subscription
class SubscriptionToggle(views.APIView):

    def post(self, *args, **kwargs):
        user = self.request.user
        course_id = self.request.data.get('course')
        course_item = get_object_or_404(Course, pk=course_id)

        subs_item = Subscription.objects.filter(user=user, course=course_item)

        if subs_item.exists():
            subs_item.delete()
            message = 'подписка удалена'
        else:
            Subscription.objects.create(user=user, course=course_item)
            message = 'подписка добавлена'

        return Response({"message": message}, status=status.HTTP_200_OK)

#Payments
class CoursePayment(views.APIView):
    """POST /lms/courses/<pk>/buy/ — создание платежа и получение ссылки на оплату."""

    def post(self, request, pk):
        course = get_object_or_404(Course, pk=pk)

        if course.price <= 0:
            return Response(
                {"detail": "У курса не задана цена для оплаты."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            product_id = create_stripe_product(course)
            price_id = create_stripe_price(course, product_id)
            payment_url, session_id = create_checkout_session(price_id)
        except StripeAPIError as e:
            return Response(
                {"detail": f"Ошибка Stripe: {e.message}"},
                status=e.status_code,
            )

        payment = Payments.objects.create(
            user=request.user,
            course=course,
            amount=course.price,
            stripe_product_id=product_id,
            stripe_price_id=price_id,
            stripe_session_id=session_id,
            payment_link=payment_url,
        )
        payment.save()
        return Response(
            {"payment_link": payment_url, "payment_id": payment.pk},
            status=status.HTTP_201_CREATED,
        )
