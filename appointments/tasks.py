from django.core.mail import send_mail
import time
from celery import shared_task
from .availability import to_clinic_time
from .models import Appointment, AppointmentStatus
from smtplib import SMTPException

@shared_task(autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,)
def send_booking_confirmation(appointment_id):
    try:
        appointment = Appointment.objects.select_related(
            "patient__user", "doctor__user"
        ).get(pk=appointment_id)
    except Appointment.DoesNotExist:
        return  # appointment was deleted before we could send the email
    if appointment.status != AppointmentStatus.CONFIRMED:
        return  # only send confirmation for confirmed appointments

    email = appointment.patient.user.email

    if not email:
        return  # nobody to send to

    when = to_clinic_time(appointment.start_time).strftime("%A %d %B %Y at %H:%M")
    doctor = appointment.doctor.user.get_full_name()

    send_mail(
        subject="Your appointment is confirmed",
        message=f"Dear {appointment.patient.user.get_full_name()},\n\n"
        f"Your appointment with Dr. {doctor} is confirmed for {when}.\n\n"
        "Thank you for choosing Savannah Clinic.",
        from_email=None,  # None uses DEFAULT_FROM_EMAIL from settings
        recipient_list=[email],
    )
