from django.urls import path

from .admin_views import GetMeasurementUnitView

urlpatterns = [
    path('ingredient/unit/', GetMeasurementUnitView.as_view(), name='get_measurement_unit'),
]