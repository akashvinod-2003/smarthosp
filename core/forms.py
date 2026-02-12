from datetime import datetime, timedelta

from django import forms
from django.contrib.auth.forms import UserCreationForm
from django.contrib.auth.models import User
from django.utils import timezone

from .models import (
    Appointment,
    AppointmentStatus,
    DoctorAvailability,
    DoctorProfile,
    PatientProfile,
    StaffProfile,
)


class PatientRegistrationForm(UserCreationForm):
    email = forms.EmailField(required=True)
    phone = forms.CharField(max_length=30, required=False)
    date_of_birth = forms.DateField(required=False, widget=forms.DateInput(attrs={'type': 'date'}))
    address = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            PatientProfile.objects.create(
                user=user,
                phone=self.cleaned_data.get('phone', ''),
                date_of_birth=self.cleaned_data.get('date_of_birth'),
                address=self.cleaned_data.get('address', ''),
            )
        return user


class DoctorOnboardingForm(UserCreationForm):
    email = forms.EmailField(required=True)
    specialization = forms.CharField(max_length=100)
    consultation_minutes = forms.IntegerField(min_value=5, max_value=120, initial=15)
    default_start_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}), initial='09:00')
    default_end_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}), initial='17:00')

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            doctor = DoctorProfile.objects.create(
                user=user,
                specialization=self.cleaned_data['specialization'],
                consultation_minutes=self.cleaned_data['consultation_minutes'],
                default_start_time=self.cleaned_data['default_start_time'],
                default_end_time=self.cleaned_data['default_end_time'],
            )
            for weekday in range(0, 5):
                DoctorAvailability.objects.create(
                    doctor=doctor,
                    weekday=weekday,
                    start_time=doctor.default_start_time,
                    end_time=doctor.default_end_time,
                    slot_minutes=doctor.consultation_minutes,
                )
        return user


class StaffOnboardingForm(UserCreationForm):
    email = forms.EmailField(required=True)
    role = forms.ChoiceField(choices=StaffProfile.ROLE_CHOICES)
    department = forms.CharField(max_length=100, required=False)
    phone = forms.CharField(max_length=30, required=False)

    class Meta:
        model = User
        fields = ('username', 'first_name', 'last_name', 'email', 'password1', 'password2')

    def save(self, commit=True):
        user = super().save(commit=False)
        user.email = self.cleaned_data['email']
        if commit:
            user.save()
            StaffProfile.objects.create(
                user=user,
                role=self.cleaned_data['role'],
                department=self.cleaned_data.get('department', ''),
                phone=self.cleaned_data.get('phone', ''),
            )
        return user


class AppointmentRequestForm(forms.Form):
    doctor = forms.ModelChoiceField(queryset=DoctorProfile.objects.select_related('user').all())
    requested_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    requested_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    reason = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def clean_requested_date(self):
        requested_date = self.cleaned_data['requested_date']
        if requested_date < timezone.localdate():
            raise forms.ValidationError('Appointment date cannot be in the past.')
        return requested_date

    def clean(self):
        cleaned_data = super().clean()
        requested_date = cleaned_data.get('requested_date')
        requested_time = cleaned_data.get('requested_time')
        if requested_date and requested_time:
            requested_dt = datetime.combine(requested_date, requested_time)
            if timezone.is_naive(requested_dt):
                requested_dt = timezone.make_aware(requested_dt, timezone.get_current_timezone())
            if requested_dt < timezone.now():
                raise forms.ValidationError('Appointment time must be in the future.')
        return cleaned_data


class AppointmentStatusForm(forms.ModelForm):
    class Meta:
        model = Appointment
        fields = ('status',)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['status'].choices = AppointmentStatus.choices


class DoctorAvailabilityForm(forms.ModelForm):
    class Meta:
        model = DoctorAvailability
        fields = ('weekday', 'start_time', 'end_time', 'slot_minutes')
        widgets = {
            'start_time': forms.TimeInput(attrs={'type': 'time'}),
            'end_time': forms.TimeInput(attrs={'type': 'time'}),
        }

    def clean(self):
        cleaned_data = super().clean()
        start_time = cleaned_data.get('start_time')
        end_time = cleaned_data.get('end_time')
        if start_time and end_time and end_time <= start_time:
            raise forms.ValidationError('End time must be after start time.')
        return cleaned_data


class EmergencyAppointmentForm(forms.Form):
    patient = forms.ModelChoiceField(queryset=PatientProfile.objects.select_related('user').all())
    scheduled_date = forms.DateField(widget=forms.DateInput(attrs={'type': 'date'}))
    scheduled_time = forms.TimeField(widget=forms.TimeInput(attrs={'type': 'time'}))
    duration_minutes = forms.IntegerField(min_value=5, max_value=240, required=False)
    reason = forms.CharField(required=False, widget=forms.Textarea(attrs={'rows': 3}))

    def clean(self):
        cleaned_data = super().clean()
        scheduled_date = cleaned_data.get('scheduled_date')
        scheduled_time = cleaned_data.get('scheduled_time')
        if not scheduled_date or not scheduled_time:
            return cleaned_data

        requested_dt = datetime.combine(scheduled_date, scheduled_time)
        if timezone.is_naive(requested_dt):
            requested_dt = timezone.make_aware(requested_dt, timezone.get_current_timezone())

        if requested_dt < timezone.now() - timedelta(minutes=1):
            raise forms.ValidationError('Emergency time cannot be in the past.')

        return cleaned_data
