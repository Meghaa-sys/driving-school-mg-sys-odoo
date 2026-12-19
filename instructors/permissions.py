from rest_framework.permissions import BasePermission
from school.models import Instructor


class IsInstructor(BasePermission):
    def has_permission(self, request, view):
        if not request.user or getattr(request.user, 'role', None) != 'instructor':
            return False
        view.instructor = getattr(request.user, 'dev_record', None) if hasattr(request.user, 'dev_record') else Instructor.objects.filter(user_id=request.user.pk).first()
        return view.instructor is not None
