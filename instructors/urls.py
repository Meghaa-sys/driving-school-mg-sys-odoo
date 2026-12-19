from django.urls import include, path
from rest_framework.routers import DefaultRouter
from .views import Dashboard, LessonViewSet

router = DefaultRouter()
router.register('lessons', LessonViewSet, basename='instructor-lesson')
urlpatterns = [path('dashboard/', Dashboard.as_view()), path('', include(router.urls))]
