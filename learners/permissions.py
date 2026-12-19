from rest_framework.permissions import BasePermission
from school.models import Learner


class IsLearner(BasePermission):
    def has_permission(self, request, view):
        if not request.user or getattr(request.user, 'role', None) != 'learner':
            return False
        view.learner = getattr(request.user, 'dev_record', None) if hasattr(request.user, 'dev_record') else Learner.objects.select_related('course').filter(user_id=request.user.pk).first()
        return view.learner is not None
