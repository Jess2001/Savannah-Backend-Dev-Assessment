from datetime import datetime, timezone

import pytest

from appointments.models import Appointment, AppointmentStatus
from appointments.tasks import send_booking_confirmation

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
