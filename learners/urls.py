from django.urls import path
from .views import AvailableSlots, BookSlot, CancelSlot, Courses, Dashboard, Lessons, Payments, Progress

urlpatterns = [
    path('dashboard/', Dashboard.as_view()),
    path('courses/', Courses.as_view()),
    path('slots/available/', AvailableSlots.as_view()),
    path('slots/<uuid:pk>/book/', BookSlot.as_view()),
    path('slots/<uuid:pk>/cancel/', CancelSlot.as_view()),
    path('lessons/', Lessons.as_view()),
    path('progress/', Progress.as_view()),
    path('payments/', Payments.as_view()),
]
