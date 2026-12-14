from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView


class HealthCheckView(APIView):
    """Minimal endpoint confirming the Django service is up."""

    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"status": "ok", "service": "anki-generator-core"})
