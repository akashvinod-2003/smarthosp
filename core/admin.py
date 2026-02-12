from django.contrib import admin

from .models import (
    Appointment,
    DoctorAvailability,
    DoctorProfile,
    Notification,
    PatientProfile,
    StaffProfile,
)


@admin.register(PatientProfile)
class PatientProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'date_of_birth', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name')


@admin.register(DoctorProfile)
class DoctorProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'specialization', 'consultation_minutes', 'created_at')
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'specialization')


@admin.register(StaffProfile)
class StaffProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'role', 'department', 'phone', 'created_at')
    list_filter = ('role',)
    search_fields = ('user__username', 'user__first_name', 'user__last_name', 'department')


@admin.register(DoctorAvailability)
class DoctorAvailabilityAdmin(admin.ModelAdmin):
    list_display = ('doctor', 'weekday', 'start_time', 'end_time', 'slot_minutes')
    list_filter = ('weekday',)


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ('patient', 'doctor', 'scheduled_for', 'status', 'is_emergency', 'queue_position')
    list_filter = ('status', 'is_emergency', 'doctor')
    search_fields = ('patient__user__username', 'doctor__user__username')


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('user', 'kind', 'created_at', 'is_read')
    list_filter = ('kind', 'is_read')
