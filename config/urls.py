from django.urls import path, include
from rest_framework.routers import DefaultRouter
from school.views import CourseViewSet, InstructorViewSet, LearnerViewSet, SlotViewSet, PaymentViewSet, Dashboard
router = DefaultRouter()
router.register('courses', CourseViewSet)
router.register('instructors', InstructorViewSet)
router.register('learners', LearnerViewSet, basename='learner')
router.register('slots', SlotViewSet)
router.register('payments', PaymentViewSet)
urlpatterns = [path('api/admin/dashboard/', Dashboard.as_view()), path('api/admin/', include(router.urls)), path('api/instructor/', include('instructors.urls')), path('api/learner/', include('learners.urls'))]
