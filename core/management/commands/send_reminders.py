from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from core.models import Appointment, AppointmentStatus, Notification
from core.services import create_notification


class Command(BaseCommand):
    help = 'Send reminder notifications for upcoming appointments within 24 hours.'

    def handle(self, *args, **options):
        now = timezone.now()
        upcoming_cutoff = now + timedelta(hours=24)
        appointments = Appointment.objects.filter(
            status=AppointmentStatus.SCHEDULED,
            reminder_sent=False,
            scheduled_for__range=(now, upcoming_cutoff),
        )

        count = 0
        for appointment in appointments:
            create_notification(
                appointment.patient.user,
                f'Reminder: appointment with {appointment.doctor} at {appointment.scheduled_for:%Y-%m-%d %H:%M}.',
                appointment=appointment,
                kind=Notification.KIND_REMINDER,
            )
            appointment.reminder_sent = True
            appointment.save(update_fields=['reminder_sent'])
            count += 1

        self.stdout.write(self.style.SUCCESS(f'Sent {count} reminder(s).'))
