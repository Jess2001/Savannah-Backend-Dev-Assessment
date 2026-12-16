from datetime import timedelta
from smtplib import SMTPException

from celery import shared_task
from django.core.mail import send_mail
from django.db.models import F
from django.utils import timezone

from .availability import to_clinic_time
from .models import Appointment, AppointmentStatus

REMINDER_LEAD = timedelta(hours=24)

# Retry temporary failures (network, email server) with growing, jittered waits.
RETRY = dict(
    autoretry_for=(OSError, SMTPException),
    retry_backoff=True,
    retry_jitter=True,
    max_retries=5,
)


def _load_emailable(appointment_id):
    """Return the appointment if it is still confirmed and the patient has an
    email address, otherwise None (nothing to send)."""
    try:
        appointment = Appointment.objects.select_related(
            "patient__user", "doctor__user"
        ).get(pk=appointment_id)
    except Appointment.DoesNotExist:
        return None
    if appointment.status != AppointmentStatus.CONFIRMED:
        return None
    if not appointment.patient.user.email:
        return None
    return appointment


def _email_patient(appointment, subject, template):
    when = to_clinic_time(appointment.start_time).strftime("%A %d %B %Y at %H:%M")
    doctor = appointment.doctor.user.get_full_name()
    name = appointment.patient.user.get_full_name()
    send_mail(
        subject=subject,
        message=f"Dear {name},\n\n"
        + template.format(doctor=doctor, when=when)
        + "\n\nThank you for choosing Savannah Clinic.",
        from_email=None,  # None uses DEFAULT_FROM_EMAIL from settings
        recipient_list=[appointment.patient.user.email],
    )


@shared_task(**RETRY)
def send_booking_confirmation(appointment_id):
    appointment = _load_emailable(appointment_id)
    if appointment:
        _email_patient(
            appointment,
            "Your appointment is confirmed",
            "Your appointment with Dr. {doctor} is confirmed for {when}.",
        )


@shared_task(**RETRY)
def send_reminder(appointment_id):
    appointment = _load_emailable(appointment_id)
    if appointment is None or appointment.reminder_sent_at:
        return  # cancelled, no email address, or already reminded
    _email_patient(
        appointment,
        "Appointment reminder",
        "This is a reminder of your appointment with Dr. {doctor} on {when}.",
    )
    # Mark as sent only after the email went out, so a failure is retried.
    Appointment.objects.filter(pk=appointment.pk).update(
        reminder_sent_at=timezone.now()
    )


@shared_task
def queue_due_reminders():
    """Runs every few minutes (Celery beat). Queues one reminder per appointment
    that starts within 24 hours, was booked more than 24 hours ahead, and has
    not been reminded yet."""
    now = timezone.now()
    due_ids = list(
        Appointment.objects.filter(
            status=AppointmentStatus.CONFIRMED,
            reminder_sent_at__isnull=True,
            start_time__gt=now,
            start_time__lte=now + REMINDER_LEAD,
            created_at__lte=F("start_time") - REMINDER_LEAD,
        )
        .exclude(patient__user__email="")
        .values_list("id", flat=True)
    )
    for appointment_id in due_ids:
        send_reminder.delay(appointment_id)
    return len(due_ids)
