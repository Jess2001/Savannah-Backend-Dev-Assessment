from django.shortcuts import render

# Create your views here.
from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from appointments.serializers import ErrorResponseSerializer

from .serializers import MeSerializer


class MeView(APIView):
    """GET /me"""

    @extend_schema(
        tags=["Account"],
        summary="Who am I?",
        description=(
            "Returns the logged-in user, including their patient or doctor id, "
            "so a client knows which ids to use in other requests."
        ),
        responses={
            200: MeSerializer,
            401: OpenApiResponse(
                ErrorResponseSerializer, description="Missing or invalid access token."
            ),
        },
    )
    def get(self, request):
        user = request.user
        patient = getattr(user, "patient_profile", None)
        doctor = getattr(user, "doctor_profile", None)
        data = {
            "id": user.pk,
            "username": user.username,
            "full_name": user.get_full_name(),
            "role": user.role,
            "patient_id": patient.pk if patient else None,
            "doctor_id": doctor.pk if doctor else None,
        }
        return Response(MeSerializer(data).data)
