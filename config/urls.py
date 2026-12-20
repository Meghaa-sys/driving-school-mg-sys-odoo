from django.urls import path, include
from school.accounts import AccountLink, CurrentAccount, DirectSignIn, DirectSignOut, Register
from rest_framework.routers import DefaultRouter
from school.views import CourseViewSet, InstructorViewSet, LearnerViewSet, SlotViewSet, PaymentViewSet, Dashboard
router = DefaultRouter()
router.register('courses', CourseViewSet)
router.register('instructors', InstructorViewSet)
router.register('learners', LearnerViewSet, basename='learner')
router.register('slots', SlotViewSet)
router.register('payments', PaymentViewSet)
urlpatterns = [
    path('api/auth/register/', Register.as_view()),
    path('api/auth/sign-in/', DirectSignIn.as_view()),
    path('api/auth/sign-out/', DirectSignOut.as_view()),
    path('api/me/', CurrentAccount.as_view()),
    path('api/admin/learners/<uuid:pk>/account/', AccountLink.as_view(), {'role': 'learner'}),
    path('api/admin/instructors/<uuid:pk>/account/', AccountLink.as_view(), {'role': 'instructor'}),
    path('api/admin/dashboard/', Dashboard.as_view()), path('api/admin/', include(router.urls)), path('api/instructor/', include('instructors.urls')), path('api/learner/', include('learners.urls'))]
