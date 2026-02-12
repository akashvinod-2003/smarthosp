from datetime import datetime, time, timedelta
from unittest import mock

from django.contrib.auth.models import User
from django.test import TestCase
from django.utils import timezone

from .forms import AppointmentRequestForm
from .models import (
    Appointment,
    DoctorAvailability,
    DoctorProfile,
    Notification,
    PatientProfile,
    StaffProfile,
)
from .services import (
    allocate_slot,
    create_appointment,
    create_emergency_appointment,
    update_queue_estimates,
)


class AppointmentLogicTests(TestCase):
    def setUp(self):
        self.patient_user = User.objects.create_user(username='patient1', password='pass1234')
        self.patient = PatientProfile.objects.create(user=self.patient_user)

        self.doctor_user = User.objects.create_user(username='doctor1', password='pass1234')
        self.doctor = DoctorProfile.objects.create(
            user=self.doctor_user,
            specialization='General Medicine',
            consultation_minutes=15,
        )
        target_date = timezone.localdate()
        DoctorAvailability.objects.create(
            doctor=self.doctor,
            weekday=target_date.weekday(),
            start_time=time(9, 0),
            end_time=time(10, 0),
            slot_minutes=15,
        )
        self.target_date = target_date

    def test_allocate_slot_free(self):
        requested_dt = datetime.combine(self.target_date, time(9, 0))
        scheduled_dt, duration_minutes, was_suggested = allocate_slot(self.doctor, requested_dt)
        self.assertEqual(duration_minutes, 15)
        self.assertEqual(scheduled_dt.time(), time(9, 0))
        self.assertFalse(was_suggested)

    def test_allocate_slot_suggests_next(self):
        requested_dt = datetime.combine(self.target_date, time(9, 0))
        create_appointment(self.patient, self.doctor, requested_dt, 'Initial')

        suggested_dt, duration_minutes, was_suggested = allocate_slot(self.doctor, requested_dt)
        self.assertEqual(duration_minutes, 15)
        self.assertEqual(suggested_dt.time(), time(9, 15))
        self.assertTrue(was_suggested)

    @mock.patch('django.utils.timezone.localtime')
    def test_queue_estimation(self, mocked_localtime):
        mocked_localtime.return_value = timezone.make_aware(datetime.combine(self.target_date, time(9, 0)))
        first_dt = datetime.combine(self.target_date, time(9, 0))
        second_dt = datetime.combine(self.target_date, time(9, 15))
        first = create_appointment(self.patient, self.doctor, first_dt, 'First')
        second = create_appointment(self.patient, self.doctor, second_dt, 'Second')

        update_queue_estimates(self.doctor, self.target_date)
        first.refresh_from_db()
        second.refresh_from_db()

        self.assertEqual(first.queue_position, 1)
        self.assertEqual(first.estimated_wait_minutes, 0)
        self.assertEqual(second.queue_position, 2)
        self.assertEqual(second.estimated_wait_minutes, 15)

    @mock.patch('django.utils.timezone.now')
    def test_appointment_form_rejects_past_time(self, mocked_now):
        fixed_now = timezone.make_aware(datetime(2026, 1, 1, 10, 0))
        mocked_now.return_value = fixed_now

        form = AppointmentRequestForm(
            data={
                'doctor': self.doctor.id,
                'requested_date': fixed_now.date(),
                'requested_time': (fixed_now - timedelta(minutes=30)).time(),
                'reason': 'Checkup',
            }
        )

        self.assertFalse(form.is_valid())
        self.assertIn('Appointment time must be in the future.', form.non_field_errors())


class StaffPortalTests(TestCase):
    def test_staff_portal_access(self):
        staff_user = User.objects.create_user(username='staff1', password='pass1234')
        StaffProfile.objects.create(user=staff_user, role='reception')
        self.client.login(username='staff1', password='pass1234')

        response = self.client.get('/dashboard/staff/portal/')
        self.assertEqual(response.status_code, 200)

    def test_staff_cancel_redirects_to_portal(self):
        staff_user = User.objects.create_user(username='staff2', password='pass1234')
        StaffProfile.objects.create(user=staff_user, role='reception')

        patient_user = User.objects.create_user(username='patient_staff', password='pass1234')
        patient = PatientProfile.objects.create(user=patient_user)

        doctor_user = User.objects.create_user(username='doctor_staff', password='pass1234')
        doctor = DoctorProfile.objects.create(user=doctor_user, specialization='General Medicine')

        appointment = Appointment.objects.create(
            patient=patient,
            doctor=doctor,
            scheduled_for=timezone.now() + timedelta(days=1),
            duration_minutes=15,
        )

        self.client.login(username='staff2', password='pass1234')
        response = self.client.get(f'/appointments/{appointment.id}/cancel/')
        self.assertRedirects(response, '/dashboard/staff/portal/')


class RoleRedirectTests(TestCase):
    def test_patient_redirect(self):
        patient_user = User.objects.create_user(username='patient2', password='pass1234')
        PatientProfile.objects.create(user=patient_user)
        self.client.login(username='patient2', password='pass1234')

        response = self.client.get('/dashboard/')
        self.assertRedirects(response, '/dashboard/patient/')


class EmergencyAppointmentTests(TestCase):
    def setUp(self):
        self.patient_user = User.objects.create_user(username='patient3', password='pass1234')
        self.patient = PatientProfile.objects.create(user=self.patient_user)

        self.patient_user_two = User.objects.create_user(username='patient4', password='pass1234')
        self.patient_two = PatientProfile.objects.create(user=self.patient_user_two)

        self.emergency_user = User.objects.create_user(username='patient5', password='pass1234')
        self.emergency_patient = PatientProfile.objects.create(user=self.emergency_user)

        self.doctor_user = User.objects.create_user(username='doctor2', password='pass1234')
        self.doctor = DoctorProfile.objects.create(
            user=self.doctor_user,
            specialization='General Medicine',
            consultation_minutes=15,
        )
        target_date = timezone.localdate()
        DoctorAvailability.objects.create(
            doctor=self.doctor,
            weekday=target_date.weekday(),
            start_time=time(9, 0),
            end_time=time(10, 0),
            slot_minutes=15,
        )
        self.target_date = target_date

    def test_emergency_inserts_and_shifts_queue(self):
        first_dt = datetime.combine(self.target_date, time(9, 0))
        second_dt = datetime.combine(self.target_date, time(9, 15))
        first = create_appointment(self.patient, self.doctor, first_dt, 'First')
        second = create_appointment(self.patient_two, self.doctor, second_dt, 'Second')

        emergency_dt = datetime.combine(self.target_date, time(9, 0))
        emergency = create_emergency_appointment(
            self.emergency_patient,
            self.doctor,
            emergency_dt,
            reason='Emergency',
            duration_minutes=15,
        )

        first.refresh_from_db()
        second.refresh_from_db()
        emergency.refresh_from_db()

        self.assertTrue(emergency.is_emergency)
        self.assertEqual(emergency.queue_position, 1)
        self.assertEqual(first.queue_position, 2)
        self.assertEqual(second.queue_position, 3)
        self.assertEqual(first.scheduled_for.time(), time(9, 15))
        self.assertEqual(second.scheduled_for.time(), time(9, 30))

        self.assertTrue(
            Notification.objects.filter(
                user=self.patient_user,
                message__icontains='Emergency case added',
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.patient_user_two,
                message__icontains='Emergency case added',
            ).exists()
        )
        self.assertTrue(
            Notification.objects.filter(
                user=self.emergency_user,
                message__icontains='Emergency appointment scheduled',
            ).exists()
        )
