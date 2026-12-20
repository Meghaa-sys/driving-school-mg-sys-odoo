import uuid
from django.db import models
from django.db.models import Q, F

class Profile(models.Model):
    id = models.UUIDField(primary_key=True)
    name = models.CharField(max_length=150)
    email = models.EmailField()
    role = models.CharField(max_length=20, choices=[(x,x) for x in ('admin','instructor','learner')])
    created_at = models.DateTimeField(auto_now_add=True)
    @property
    def is_authenticated(self): return True
    class Meta:
        db_table = 'profiles'
        constraints = [models.CheckConstraint(condition=Q(role__in=['admin','instructor','learner']), name='valid_profile_role')]

class SchoolLogin(models.Model):
    """School-managed credentials for a learner or instructor profile."""
    profile = models.OneToOneField(Profile, primary_key=True, on_delete=models.CASCADE)
    email = models.EmailField(unique=True)
    password_hash = models.CharField(max_length=128)
    session_digest = models.CharField(max_length=64, unique=True, null=True)
    expires_at = models.DateTimeField(null=True)

    class Meta:
        db_table = 'school_logins'


class Course(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    name = models.CharField(max_length=150)
    description = models.TextField(blank=True)
    fee = models.DecimalField(max_digits=10, decimal_places=2)
    duration = models.PositiveIntegerField(help_text='Lesson duration in minutes')
    total_lessons = models.PositiveIntegerField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'courses'
        constraints = [models.CheckConstraint(condition=Q(fee__gte=0), name='course_fee_nonnegative'), models.CheckConstraint(condition=Q(duration__gt=0), name='course_duration_positive'), models.CheckConstraint(condition=Q(total_lessons__gt=0), name='course_lessons_positive')]

class Instructor(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(null=True, blank=True, unique=True)
    self_link_blocked = models.BooleanField(default=False, editable=False)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta: db_table = 'instructors'

class Learner(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user_id = models.UUIDField(null=True, blank=True, unique=True)
    self_link_blocked = models.BooleanField(default=False, editable=False)
    name = models.CharField(max_length=150)
    phone = models.CharField(max_length=30)
    email = models.EmailField(blank=True)
    address = models.TextField()
    course = models.ForeignKey(Course, on_delete=models.PROTECT, related_name='learners')
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT, related_name='learners', null=True, blank=True)
    joined_date = models.DateField()
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta: db_table = 'learners'

class LearnerInsight(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT)
    learner = models.ForeignKey(Learner, on_delete=models.PROTECT)
    note = models.CharField(max_length=1000)

    class Meta:
        db_table = 'learner_insights'
        constraints = [
            models.UniqueConstraint(fields=['instructor', 'learner'], name='one_insight_per_instructor_learner')
        ]


class LessonSlot(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    instructor = models.ForeignKey(Instructor, on_delete=models.PROTECT, related_name='slots')
    learner = models.ForeignKey(Learner, on_delete=models.PROTECT, related_name='slots', null=True, blank=True)
    lesson_date = models.DateField(db_index=True)
    start_time = models.TimeField()
    end_time = models.TimeField()
    status = models.CharField(max_length=20, choices=[(x,x) for x in ('available','booked','completed','cancelled')], default='available', db_index=True)
    progress_note = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    class Meta:
        db_table = 'lesson_slots'
        indexes = [models.Index(fields=['instructor','lesson_date']), models.Index(fields=['learner','lesson_date'])]
        constraints = [models.CheckConstraint(condition=Q(end_time__gt=F('start_time')), name='slot_valid_time'), models.CheckConstraint(condition=Q(status__in=['available','booked','completed','cancelled']), name='slot_valid_status'), models.CheckConstraint(condition=(Q(status='available', learner__isnull=True) | Q(status__in=['booked','completed'], learner__isnull=False) | Q(status='cancelled')), name='slot_valid_learner')]

class Payment(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    learner = models.ForeignKey(Learner, on_delete=models.PROTECT, related_name='payments')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    payment_date = models.DateField()
    request_id = models.UUIDField(null=True, unique=True, editable=False)
    payment_method = models.CharField(max_length=10, choices=[(x,x) for x in ('cash','upi','card')])
    notes = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        db_table = 'payments'
        indexes = [models.Index(fields=['learner', '-payment_date', '-created_at'], name='payment_history_idx')]
        constraints = [models.CheckConstraint(condition=Q(amount__gt=0), name='payment_positive'), models.CheckConstraint(condition=Q(payment_method__in=['cash','upi','card']), name='payment_valid_method')]
