from rest_framework import serializers


class MeSerializer(serializers.Serializer):
    """Output-only description of the logged-in user."""

    id = serializers.IntegerField()
    username = serializers.CharField()
    full_name = serializers.CharField()
    role = serializers.CharField()
    patient_id = serializers.IntegerField(
        allow_null=True, help_text="Set for patients, otherwise null."
    )
    doctor_id = serializers.IntegerField(
        allow_null=True, help_text="Set for doctors, otherwise null."
    )
