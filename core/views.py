from datetime import datetime

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Count
from django.db.models.functions import TruncDate
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone

from .forms import (
    AppointmentRequestForm,
    AppointmentStatusForm,
    DoctorAvailabilityForm,
    DoctorOnboardingForm,
    EmergencyAppointmentForm,
    PatientRegistrationForm,
    StaffOnboardingForm,
)
from .models import (
    Appointment,
    AppointmentStatus,
    DoctorAvailability,
    DoctorProfile,
    Notification,
    PatientProfile,
    StaffProfile,
)
from .services import create_appointment, create_emergency_appointment, update_appointment_status


def is_patient(user):
    return hasattr(user, 'patient_profile')


def is_doctor(user):
    return hasattr(user, 'doctor_profile')


def is_staff_member(user):
    return hasattr(user, 'staff_profile')


def home(request):
    context = {
        'doctor_count': DoctorProfile.objects.count(),
        'patient_count': PatientProfile.objects.count(),
        'upcoming_count': Appointment.objects.filter(
            status=AppointmentStatus.SCHEDULED,
            scheduled_for__date__gte=timezone.localdate(),
        ).count(),
    }
    return render(request, 'home.html', context)


@login_required
def role_redirect(request):
    if request.user.is_staff:
        return redirect('staff_dashboard')
    if is_staff_member(request.user):
        return redirect('staff_portal')
    if is_doctor(request.user):
        return redirect('doctor_dashboard')
    if is_patient(request.user):
        return redirect('patient_dashboard')
    return redirect('home')


def register_patient(request):
    if request.method == 'POST':
        form = PatientRegistrationForm(request.POST)
        if form.is_valid():
            user = form.save()
            login(request, user)
            messages.success(request, 'Patient account created. You can now book appointments.')
            return redirect('patient_dashboard')
    else:
        form = PatientRegistrationForm()
    return render(request, 'registration/register_patient.html', {'form': form})


@login_required
@user_passes_test(lambda user: user.is_staff)
def add_doctor(request):
    if request.method == 'POST':
        form = DoctorOnboardingForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Doctor profile created. Share login details with the doctor.')
            return redirect('staff_dashboard')
    else:
        form = DoctorOnboardingForm()
    return render(request, 'registration/add_doctor.html', {'form': form})


@login_required
@user_passes_test(lambda user: user.is_staff)
def add_staff(request):
    if request.method == 'POST':
        form = StaffOnboardingForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Staff account created. Share login details securely.')
            return redirect('staff_dashboard')
    else:
        form = StaffOnboardingForm()
    return render(request, 'registration/add_staff.html', {'form': form})


@login_required
@user_passes_test(is_patient)
def patient_dashboard(request):
    profile = request.user.patient_profile
    upcoming = profile.appointments.filter(
        status=AppointmentStatus.SCHEDULED,
        scheduled_for__date__gte=timezone.localdate(),
    ).order_by('scheduled_for')
    past = profile.appointments.exclude(status=AppointmentStatus.SCHEDULED).order_by('-scheduled_for')[:5]
    notifications = request.user.notifications.filter(is_read=False)[:5]
    return render(
        request,
        'dashboards/patient_dashboard.html',
        {
            'profile': profile,
            'upcoming_appointments': upcoming,
            'recent_history': past,
            'notifications': notifications,
        },
    )


@login_required
@user_passes_test(is_doctor)
def doctor_dashboard(request):
    profile = request.user.doctor_profile
    today = timezone.localdate()
    upcoming = profile.appointments.filter(
        scheduled_for__date__gte=today,
        status=AppointmentStatus.SCHEDULED,
    ).order_by('-is_emergency', 'scheduled_for')
    todays = upcoming.filter(scheduled_for__date=today)
    return render(
        request,
        'dashboards/doctor_dashboard.html',
        {
            'profile': profile,
            'todays_appointments': todays,
            'upcoming_appointments': upcoming[:10],
        },
    )


@login_required
@user_passes_test(lambda user: user.is_staff)
def staff_dashboard(request):
    today = timezone.localdate()
    totals = Appointment.objects.aggregate(total=Count('id'))
    by_status = Appointment.objects.values('status').annotate(total=Count('id'))
    doctor_load = (
        Appointment.objects.filter(scheduled_for__date=today)
        .values('doctor__user__first_name', 'doctor__user__last_name', 'doctor__user__username')
        .annotate(total=Count('id'))
        .order_by('-total')
    )
    daily_counts = (
        Appointment.objects.annotate(day=TruncDate('scheduled_for'))
        .values('day')
        .annotate(total=Count('id'))
        .order_by('-day')[:7]
    )
    return render(
        request,
        'dashboards/staff_dashboard.html',
        {
            'totals': totals,
            'by_status': by_status,
            'doctor_load': doctor_load,
            'daily_counts': daily_counts,
        },
    )


@login_required
@user_passes_test(lambda user: user.is_staff or is_staff_member(user))
def staff_portal(request):
    today = timezone.localdate()
    todays_appointments = Appointment.objects.filter(
        scheduled_for__date=today,
        status=AppointmentStatus.SCHEDULED,
    ).select_related('patient__user', 'doctor__user').order_by('-is_emergency', 'scheduled_for')
    doctors = DoctorProfile.objects.count()
    staff_total = StaffProfile.objects.count()
    return render(
        request,
        'dashboards/staff_portal.html',
        {
            'todays_appointments': todays_appointments,
            'doctor_count': doctors,
            'staff_count': staff_total,
            'today': today,
        },
    )


@login_required
@user_passes_test(is_patient)
def book_appointment(request):
    profile = request.user.patient_profile
    if request.method == 'POST':
        form = AppointmentRequestForm(request.POST)
        if form.is_valid():
            doctor = form.cleaned_data['doctor']
            requested_date = form.cleaned_data['requested_date']
            requested_time = form.cleaned_data['requested_time']
            reason = form.cleaned_data.get('reason', '')
            requested_dt = datetime.combine(requested_date, requested_time)
            try:
                appointment = create_appointment(profile, doctor, requested_dt, reason)
            except ValueError as exc:
                messages.error(request, str(exc))
            else:
                if appointment.was_suggested:
                    messages.info(
                        request,
                        'Requested slot was full. Your appointment has been scheduled for the next available slot.',
                    )
                messages.success(request, 'Appointment confirmed.')
                return redirect('patient_dashboard')
    else:
        form = AppointmentRequestForm()

    return render(request, 'appointments/book.html', {'form': form})


@login_required
def cancel_appointment(request, appointment_id):
    appointment = get_object_or_404(Appointment, pk=appointment_id)
    if not (request.user.is_staff or is_staff_member(request.user) or appointment.patient.user == request.user):
        messages.error(request, 'You do not have permission to cancel this appointment.')
        return redirect('home')

    update_appointment_status(appointment, AppointmentStatus.CANCELLED, request.user)
    messages.success(request, 'Appointment cancelled.')
    if is_patient(request.user):
        return redirect('patient_dashboard')
    if request.user.is_staff:
        return redirect('staff_dashboard')
    return redirect('staff_portal')


@login_required
def update_status(request, appointment_id):
    if is_doctor(request.user):
        appointment = get_object_or_404(
            Appointment,
            pk=appointment_id,
            doctor=request.user.doctor_profile,
        )
    elif request.user.is_staff or is_staff_member(request.user):
        appointment = get_object_or_404(Appointment, pk=appointment_id)
    else:
        messages.error(request, 'You do not have permission to update this appointment.')
        return redirect('home')
    if request.method == 'POST':
        form = AppointmentStatusForm(request.POST, instance=appointment)
        if form.is_valid():
            update_appointment_status(appointment, form.cleaned_data['status'], request.user)
            messages.success(request, 'Appointment updated.')
            if is_doctor(request.user):
                return redirect('doctor_dashboard')
            if request.user.is_staff:
                return redirect('staff_dashboard')
            return redirect('staff_portal')
    else:
        form = AppointmentStatusForm(instance=appointment)
    return render(request, 'appointments/update_status.html', {'form': form, 'appointment': appointment})


@login_required
@user_passes_test(is_doctor)
def manage_availability(request):
    profile = request.user.doctor_profile
    if request.method == 'POST':
        form = DoctorAvailabilityForm(request.POST)
        if form.is_valid():
            availability = form.save(commit=False)
            availability.doctor = profile
            availability.save()
            messages.success(request, 'Availability added.')
            return redirect('manage_availability')
    else:
        form = DoctorAvailabilityForm()
    availabilities = profile.availabilities.all()
    return render(
        request,
        'appointments/availability.html',
        {'form': form, 'availabilities': availabilities, 'profile': profile},
    )


@login_required
@user_passes_test(is_doctor)
def add_emergency(request):
    profile = request.user.doctor_profile
    if request.method == 'POST':
        form = EmergencyAppointmentForm(request.POST)
        if form.is_valid():
            patient = form.cleaned_data['patient']
            scheduled_date = form.cleaned_data['scheduled_date']
            scheduled_time = form.cleaned_data['scheduled_time']
            duration_minutes = form.cleaned_data.get('duration_minutes') or profile.consultation_minutes
            reason = form.cleaned_data.get('reason', '')
            requested_dt = datetime.combine(scheduled_date, scheduled_time)
            create_emergency_appointment(
                patient,
                profile,
                requested_dt,
                reason,
                duration_minutes,
            )
            messages.success(
                request,
                'Emergency appointment added. Queue updated and patients notified.',
            )
            return redirect('doctor_dashboard')
    else:
        now = timezone.localtime()
        form = EmergencyAppointmentForm(
            initial={
                'scheduled_date': now.date(),
                'scheduled_time': now.time().replace(second=0, microsecond=0),
                'duration_minutes': profile.consultation_minutes,
            }
        )
    return render(request, 'appointments/emergency.html', {'form': form, 'profile': profile})


@login_required
def notifications(request):
    notification_list = Notification.objects.filter(user=request.user)
    if request.method == 'POST':
        notification_list.update(is_read=True)
        messages.success(request, 'Notifications marked as read.')
        return redirect('notifications')
    return render(request, 'notifications/list.html', {'notifications': notification_list})
