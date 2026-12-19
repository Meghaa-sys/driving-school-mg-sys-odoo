from rest_framework.permissions import BasePermission
from school.models import Learner


class IsLearner(BasePermission):
    def has_permission(self, request, view):
        if not request.user or getattr(request.user, 'role', None) != 'learner':
            return False
        view.learner = Learner.objects.select_related('course').filter(user_id=request.user.pk, is_active=True).first()
        return view.learner is not None
