# How to Run the Smart Hospital App

This guide explains how the Django app starts and how the main modules work together.

## Prerequisites
- Python 3.9+
- Pip

## Install and configure
1. Install dependencies:

```bash
pip install -r requirements.txt
```

2. Configure environment variables (optional but recommended):

```bash
set DJANGO_SECRET_KEY=change-me
set DJANGO_DEBUG=True
set DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
```

## Database and admin setup
1. Apply migrations:

```bash
python manage.py migrate
```

2. Create an admin user:

```bash
python manage.py createsuperuser
```

## Run the server
```bash
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

## How the app runs
- **Patient module**: Patients self-register at `/register/patient/`, then book appointments from their dashboard. The system confirms or suggests the next slot based on availability.
- **Doctor module**: Doctors do not self-register. Admin staff add doctors through the admin module, then share login details with them.
- **Staff module**: Reception and nursing staff log in and use the staff portal at `/dashboard/staff/portal/` to track today's queue and update statuses.
- **Admin module**: Admin staff sign in at `/accounts/login/` and use the analytics dashboard at `/dashboard/staff/`. They can add doctors via `/staff/doctors/add/`, add staff via `/staff/team/add/`, or manage full data in Django admin at `/admin/`.
- **AI logic**: Rule-based allocation checks doctor availability and assigns the requested slot or the next available slot. Queue prediction estimates waiting time based on appointment count and slot length.
- **Notifications**: The system writes notifications for bookings and status updates. Optional reminders can be sent with a command.

## Send reminders
Send reminders for appointments within the next 24 hours:

```bash
python manage.py send_reminders
```
