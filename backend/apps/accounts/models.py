import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models
from django.db.models.functions import Lower

class User(AbstractUser):
    class Role(models.TextChoices):
        ADMIN = "admin", "Admin"
        OFFICE = "office", "Office staff"
        INSTRUCTOR = "instructor", "Instructor"
        LEARNER = "learner", "Learner"
        PARENT = "parent", "Parent"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = models.EmailField(unique=True)
    phone = models.CharField(max_length=32, unique=True, null=True, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices)
    REQUIRED_FIELDS = ["email", "role"]

    class Meta:
        constraints = [models.UniqueConstraint(Lower("email"), name="accounts_user_email_ci_unique")]


USER_ROLE_CHOICES = User.Role.choices


class AccountAuditEvent(models.Model):
    user = models.ForeignKey(User, on_delete=models.PROTECT, related_name="account_audit_events")
    actor = models.ForeignKey(User, on_delete=models.PROTECT, null=True, related_name="performed_account_actions")
    action = models.CharField(max_length=50)
    created_at = models.DateTimeField(auto_now_add=True)
