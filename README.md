# AI-Based Smart Hospital Appointment System

Rule-based Django application to manage patients, doctors, appointments, queue prediction, and notifications.

## Features
- Patient registration and appointment booking
- Admin-created doctor profiles + availability management
- Staff portal for front-desk and nursing operations
- Rule-based slot allocation (confirm or suggest next slot)
- Queue estimation based on scheduled appointments
- Notifications and reminders
- Admin analytics dashboard and Django admin integration

## Quick start
1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Set environment variables (optional for local dev):

```bash
set DJANGO_SECRET_KEY=change-me #change it
set DJANGO_DEBUG=True
set DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

4. Run migrations:

```bash
python manage.py migrate
```

5. Create an admin user:

```bash
python manage.py createsuperuser
```

6. Start the server:

```bash
python manage.py runserver
```

See `HOW_TO_RUN.md` for the full flow and module behavior.

## Reminder notifications
Send reminders for appointments within the next 24 hours:

```bash
python manage.py send_reminders
```

## Apps and modules
- Patient module: registration, booking, reminders, history
- Doctor module: availability, queue view, status updates
- Staff module: daily queue management and status updates
- Admin module: analytics dashboard + Django admin + doctor/staff onboarding
- AI logic: rule-based slot allocation and queue estimation
