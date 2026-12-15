from datetime import datetime, timedelta, timezone
from unittest.mock import patch

import pytest
from django.utils import timezone as dj_timezone

from appointments.models import Appointment, AppointmentStatus
from appointments.tasks import (
    queue_due_reminders,
    send_booking_confirmation,
    send_reminder,
)

pytestmark = pytest.mark.django_db

SLOT = datetime(2030, 1, 7, 6, 0, tzinfo=timezone.utc)  # 09:00 in Nairobi


def make_appointment(patient, doctor, **extra):
    return Appointment.objects.create(
        patient=patient, doctor=doctor, start_time=SLOT, **extra
    )


def test_confirmation_email_shows_clinic_time(mailoutbox, patient, doctor):
    patient.user.email = "peter@example.com"
    patient.user.save()
    appointment = make_appointment(patient, doctor)

    send_booking_confirmation(appointment.pk)

    assert len(mailoutbox) == 1
    assert mailoutbox[0].to == ["peter@example.com"]
    assert "09:00" in mailoutbox[0].body  # Nairobi time, not 06:00 UTC


def test_no_email_when_patient_has_no_address(mailoutbox, patient, doctor):
    appointment = make_appointment(patient, doctor)

    send_booking_confirmation(appointment.pk)

    assert mailoutbox == []


def test_no_email_for_cancelled_appointment(mailoutbox, patient, doctor):
    patient.user.email = "peter@example.com"
    patient.user.save()
    appointment = make_appointment(
        patient,
        doctor,
        status=AppointmentStatus.CANCELLED,
        cancellation_reason="changed my mind",
    )

    send_booking_confirmation(appointment.pk)

    assert mailoutbox == []


def test_missing_appointment_is_ignored(mailoutbox):
    send_booking_confirmation(999999)

    assert mailoutbox == []


# ---------- reminders ----------


def hours_from_now(patient, doctor, hours, booked_days_ago=3, **extra):
    """An appointment starting `hours` from now, created `booked_days_ago` ago."""
    now = dj_timezone.now()
    appointment = Appointment.objects.create(
        patient=patient,
        doctor=doctor,
        start_time=now + timedelta(hours=hours),
        **extra,
    )
    Appointment.objects.filter(pk=appointment.pk).update(
        created_at=now - timedelta(days=booked_days_ago)
    )
    return appointment


def test_only_appointments_due_for_a_reminder_are_queued(patient, doctor):
    patient.user.email = "peter@example.com"
    patient.user.save()
    due = hours_from_now(patient, doctor, 20)
    hours_from_now(patient, doctor, 30)  # too far away
    hours_from_now(patient, doctor, 19, booked_days_ago=0)  # booked just now
    hours_from_now(
        patient,
        doctor,
        22,
        status=AppointmentStatus.CANCELLED,
        cancellation_reason="changed my mind",
    )
    hours_from_now(patient, doctor, 21, reminder_sent_at=dj_timezone.now())

    with patch.object(send_reminder, "delay") as delay:
        assert queue_due_reminders() == 1

    delay.assert_called_once_with(due.pk)


def test_patient_without_email_is_not_queued(patient, doctor):
    hours_from_now(patient, doctor, 20)

    with patch.object(send_reminder, "delay") as delay:
        assert queue_due_reminders() == 0

    delay.assert_not_called()


def test_reminder_is_sent_only_once(mailoutbox, patient, doctor):
    patient.user.email = "peter@example.com"
    patient.user.save()
    appointment = hours_from_now(patient, doctor, 20)

    send_reminder(appointment.pk)
    send_reminder(appointment.pk)

    assert len(mailoutbox) == 1
    appointment.refresh_from_db()
    assert appointment.reminder_sent_at is not None
