from drf_spectacular.utils import OpenApiResponse, extend_schema
from rest_framework.response import Response
from rest_framework.views import APIView

from appointments.serializers import ErrorResponseSerializer

from .models import Doctor
from .serializers import DoctorSerializer


class DoctorListView(APIView):
    """GET /doctors"""

    @extend_schema(
        tags=["Doctors"],
        summary="List active doctors",
        description=(
            "Returns every active doctor with their specialty and working weekdays, "
            "so a client can offer a choice before asking for availability. "
            "Any authenticated user may call this."
        ),
        responses={
            200: DoctorSerializer(many=True),
            401: OpenApiResponse(
                ErrorResponseSerializer, description="Missing or invalid access token."
            ),
        },
    )
    def get(self, request):
        doctors = (
            Doctor.objects.filter(is_active=True)
            .select_related("user")
            .prefetch_related("working_hours")
            .order_by("user__first_name", "user__last_name")
        )
        return Response(DoctorSerializer(doctors, many=True).data)
