from datetime import time, timedelta

from django.conf import settings
from django.db import models


class PatientProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='patient_profile',
    )
    phone = models.CharField(max_length=30, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    address = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Patient: {self.user.get_full_name() or self.user.username}'


class DoctorProfile(models.Model):
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='doctor_profile',
    )
    specialization = models.CharField(max_length=100)
    consultation_minutes = models.PositiveIntegerField(default=15)
    default_start_time = models.TimeField(default=time(9, 0))
    default_end_time = models.TimeField(default=time(17, 0))
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Dr. {self.user.get_full_name() or self.user.username}'


class StaffProfile(models.Model):
    ROLE_CHOICES = [
        ('reception', 'Reception'),
        ('nurse', 'Nurse'),
        ('technician', 'Technician'),
        ('pharmacist', 'Pharmacist'),
        ('admin_assistant', 'Admin assistant'),
        ('other', 'Other'),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='staff_profile',
    )
    role = models.CharField(max_length=30, choices=ROLE_CHOICES, default='reception')
    department = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f'Staff: {self.user.get_full_name() or self.user.username}'


class DoctorAvailability(models.Model):
    WEEKDAY_CHOICES = [
        (0, 'Monday'),
        (1, 'Tuesday'),
        (2, 'Wednesday'),
        (3, 'Thursday'),
        (4, 'Friday'),
        (5, 'Saturday'),
        (6, 'Sunday'),
    ]

    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='availabilities')
    weekday = models.IntegerField(choices=WEEKDAY_CHOICES)
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_minutes = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        unique_together = ('doctor', 'weekday', 'start_time', 'end_time')
        ordering = ['weekday', 'start_time']

    def __str__(self):
        return f'{self.doctor} - {self.get_weekday_display()} {self.start_time}-{self.end_time}'


class AppointmentStatus(models.TextChoices):
    SCHEDULED = 'scheduled', 'Scheduled'
    COMPLETED = 'completed', 'Completed'
    CANCELLED = 'cancelled', 'Cancelled'
    NO_SHOW = 'no_show', 'No show'


class Appointment(models.Model):
    patient = models.ForeignKey(PatientProfile, on_delete=models.CASCADE, related_name='appointments')
    doctor = models.ForeignKey(DoctorProfile, on_delete=models.CASCADE, related_name='appointments')
    scheduled_for = models.DateTimeField()
    duration_minutes = models.PositiveIntegerField(default=15)
    status = models.CharField(
        max_length=20,
        choices=AppointmentStatus.choices,
        default=AppointmentStatus.SCHEDULED,
    )
    is_emergency = models.BooleanField(default=False)
    reason = models.TextField(blank=True)
    queue_position = models.PositiveIntegerField(null=True, blank=True)
    estimated_wait_minutes = models.PositiveIntegerField(null=True, blank=True)
    was_suggested = models.BooleanField(default=False)
    reminder_sent = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['scheduled_for']

    def __str__(self):
        return f'{self.patient} with {self.doctor} at {self.scheduled_for}'

    @property
    def scheduled_end(self):
        return self.scheduled_for + timedelta(minutes=self.duration_minutes)


class Notification(models.Model):
    KIND_REMINDER = 'reminder'
    KIND_UPDATE = 'update'
    KIND_ALERT = 'alert'

    KIND_CHOICES = [
        (KIND_REMINDER, 'Reminder'),
        (KIND_UPDATE, 'Update'),
        (KIND_ALERT, 'Alert'),
    ]

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='notifications')
    appointment = models.ForeignKey(
        Appointment,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='notifications',
    )
    kind = models.CharField(max_length=20, choices=KIND_CHOICES, default=KIND_UPDATE)
    message = models.TextField()
    is_read = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} - {self.kind}'
