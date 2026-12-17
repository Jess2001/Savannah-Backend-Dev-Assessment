from rest_framework import serializers
from doctors.models import Doctor

class DoctorSerializer(serializers.ModelSerializer):
    """Output-only representation of an active doctor, for the booking page."""

    name = serializers.SerializerMethodField()
    working_days = serializers.SerializerMethodField(
        help_text="Weekdays the doctor works, 0 = Monday ... 6 = Sunday."
    )

    class Meta:
        model = Doctor
        fields = ["id", "name", "specialization", "working_days"]

    def get_name(self, obj) -> str:
        return str(obj)

    def get_working_days(self, obj) -> list[int]:
        # Uses the prefetched working_hours, so listing doctors needs no extra queries.
        return sorted(hour.weekday for hour in obj.working_hours.all())
