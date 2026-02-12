from django.urls import path
from django.contrib.auth import views as auth_views

from . import views

urlpatterns = [
    path('', views.home, name='home'),
    path('register/patient/', views.register_patient, name='register_patient'),
    path('staff/doctors/add/', views.add_doctor, name='add_doctor'),
    path('staff/team/add/', views.add_staff, name='add_staff'),
    path('accounts/login/', auth_views.LoginView.as_view(template_name='registration/login.html'), name='login'),
    path('accounts/logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('dashboard/', views.role_redirect, name='role_redirect'),
    path('dashboard/patient/', views.patient_dashboard, name='patient_dashboard'),
    path('dashboard/doctor/', views.doctor_dashboard, name='doctor_dashboard'),
    path('dashboard/staff/', views.staff_dashboard, name='staff_dashboard'),
    path('dashboard/staff/portal/', views.staff_portal, name='staff_portal'),
    path('appointments/book/', views.book_appointment, name='book_appointment'),
    path('appointments/emergency/', views.add_emergency, name='add_emergency'),
    path('appointments/<int:appointment_id>/cancel/', views.cancel_appointment, name='cancel_appointment'),
    path('appointments/<int:appointment_id>/status/', views.update_status, name='update_status'),
    path('appointments/availability/', views.manage_availability, name='manage_availability'),
    path('notifications/', views.notifications, name='notifications'),
]
