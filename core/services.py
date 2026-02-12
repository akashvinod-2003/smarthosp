from datetime import datetime, timedelta

from django.db import transaction
from django.utils import timezone

from .models import Appointment, AppointmentStatus, DoctorAvailability, Notification


def _aware_datetime(value):
    tz = timezone.get_current_timezone()
    if timezone.is_aware(value):
        return value
    return timezone.make_aware(value, tz)


def build_slots_for_date(doctor, target_date):
    slots = []
    availabilities = list(
        DoctorAvailability.objects.filter(
            doctor=doctor,
            weekday=target_date.weekday(),
        ).order_by('start_time')
    )

    if not availabilities:
        if not DoctorAvailability.objects.filter(doctor=doctor).exists():
            if target_date.weekday() < 5:
                slot_minutes = doctor.consultation_minutes
                start_dt = _aware_datetime(datetime.combine(target_date, doctor.default_start_time))
                end_dt = _aware_datetime(datetime.combine(target_date, doctor.default_end_time))
                while start_dt + timedelta(minutes=slot_minutes) <= end_dt:
                    slots.append((start_dt, slot_minutes))
                    start_dt += timedelta(minutes=slot_minutes)
        return slots
    for availability in availabilities:
        slot_minutes = availability.slot_minutes or doctor.consultation_minutes
        start_dt = _aware_datetime(datetime.combine(target_date, availability.start_time))
        end_dt = _aware_datetime(datetime.combine(target_date, availability.end_time))
        while start_dt + timedelta(minutes=slot_minutes) <= end_dt:
            slots.append((start_dt, slot_minutes))
            start_dt += timedelta(minutes=slot_minutes)
    return slots


def _appointments_for_day(doctor, target_date):
    return Appointment.objects.filter(
        doctor=doctor,
        scheduled_for__date=target_date,
        status=AppointmentStatus.SCHEDULED,
    ).order_by('scheduled_for', '-is_emergency')


def is_slot_available(doctor, start_dt, duration_minutes):
    start_dt = _aware_datetime(start_dt)
    end_dt = start_dt + timedelta(minutes=duration_minutes)
    existing = _appointments_for_day(doctor, start_dt.date())

    for appointment in existing:
        if start_dt < appointment.scheduled_end and appointment.scheduled_for < end_dt:
            return False
    return True


def allocate_slot(doctor, requested_dt, search_days=7):
    requested_dt = _aware_datetime(requested_dt)

    for day_offset in range(search_days + 1):
        target_date = requested_dt.date() + timedelta(days=day_offset)
        slots = build_slots_for_date(doctor, target_date)
        if not slots:
            continue

        for start_dt, slot_minutes in slots:
            if day_offset == 0 and start_dt < requested_dt:
                continue
            if is_slot_available(doctor, start_dt, slot_minutes):
                was_suggested = start_dt != requested_dt
                return start_dt, slot_minutes, was_suggested

    raise ValueError('No available slot found in the next week.')


def update_queue_estimates(doctor, target_date):
    appointments = list(_appointments_for_day(doctor, target_date))
    if not appointments:
        return

    if target_date == timezone.localdate():
        base_time = timezone.localtime()
    else:
        base_time = appointments[0].scheduled_for

    wait_minutes = 0
    current_time = base_time
    for index, appointment in enumerate(appointments, start=1):
        if current_time < appointment.scheduled_for:
            current_time = appointment.scheduled_for
        appointment.queue_position = index
        wait_minutes = int((current_time - base_time).total_seconds() // 60)
        appointment.estimated_wait_minutes = max(wait_minutes, 0)
        current_time += timedelta(minutes=appointment.duration_minutes)
    Appointment.objects.bulk_update(appointments, ['queue_position', 'estimated_wait_minutes'])


def create_notification(user, message, appointment=None, kind=Notification.KIND_UPDATE):
    Notification.objects.create(
        user=user,
        appointment=appointment,
        kind=kind,
        message=message,
    )


@transaction.atomic
def create_appointment(patient, doctor, requested_dt, reason):
    requested_dt = _aware_datetime(requested_dt)
    if requested_dt < timezone.now():
        raise ValueError('Requested appointment time must be in the future.')

    scheduled_for, duration_minutes, was_suggested = allocate_slot(doctor, requested_dt)

    appointment = Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        scheduled_for=scheduled_for,
        duration_minutes=duration_minutes,
        reason=reason,
        was_suggested=was_suggested,
    )

    update_queue_estimates(doctor, scheduled_for.date())

    create_notification(
        patient.user,
        f'Appointment booked with {doctor} for {scheduled_for:%Y-%m-%d %H:%M}.',
        appointment=appointment,
        kind=Notification.KIND_UPDATE,
    )
    create_notification(
        doctor.user,
        f'New appointment with {patient.user.get_full_name() or patient.user.username} at {scheduled_for:%Y-%m-%d %H:%M}.',
        appointment=appointment,
        kind=Notification.KIND_ALERT,
    )

    return appointment


@transaction.atomic
def create_emergency_appointment(patient, doctor, start_dt, reason='', duration_minutes=None):
    start_dt = _aware_datetime(start_dt)
    duration_minutes = duration_minutes or doctor.consultation_minutes

    affected = list(
        Appointment.objects.select_for_update().filter(
            doctor=doctor,
            scheduled_for__date=start_dt.date(),
            status=AppointmentStatus.SCHEDULED,
            scheduled_for__gte=start_dt,
        ).order_by('scheduled_for')
    )

    for appointment in affected:
        appointment.scheduled_for += timedelta(minutes=duration_minutes)

    if affected:
        Appointment.objects.bulk_update(affected, ['scheduled_for'])

    emergency = Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        scheduled_for=start_dt,
        duration_minutes=duration_minutes,
        reason=reason,
        is_emergency=True,
    )

    dates_to_update = {start_dt.date()}
    for appointment in affected:
        dates_to_update.add(appointment.scheduled_for.date())

    for target_date in dates_to_update:
        update_queue_estimates(doctor, target_date)

    for appointment in affected:
        create_notification(
            appointment.patient.user,
            (
                'Emergency case added. Your appointment with '
                f'{doctor} has been moved to {appointment.scheduled_for:%Y-%m-%d %H:%M}. '
                'Please arrive later.'
            ),
            appointment=appointment,
            kind=Notification.KIND_ALERT,
        )

    create_notification(
        patient.user,
        f'Emergency appointment scheduled with {doctor} at {start_dt:%Y-%m-%d %H:%M}.',
        appointment=emergency,
        kind=Notification.KIND_ALERT,
    )
    create_notification(
        doctor.user,
        (
            'Emergency appointment added for '
            f'{patient.user.get_full_name() or patient.user.username} '
            f'at {start_dt:%Y-%m-%d %H:%M}.'
        ),
        appointment=emergency,
        kind=Notification.KIND_ALERT,
    )

    return emergency


@transaction.atomic
def update_appointment_status(appointment, status, actor):
    appointment.status = status
    appointment.save(update_fields=['status', 'updated_at'])
    update_queue_estimates(appointment.doctor, appointment.scheduled_for.date())

    create_notification(
        appointment.patient.user,
        f'Appointment status updated to {appointment.get_status_display()} by {actor.get_full_name() or actor.username}.',
        appointment=appointment,
        kind=Notification.KIND_UPDATE,
    )
    create_notification(
        appointment.doctor.user,
        f'Appointment status updated to {appointment.get_status_display()} by {actor.get_full_name() or actor.username}.',
        appointment=appointment,
        kind=Notification.KIND_ALERT,
    )
    return appointment
