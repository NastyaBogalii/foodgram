from django.contrib import admin
from django.urls import include, path

from .views import short_link

urlpatterns = [
    path('api/', include('api.urls')),
    path('admin/', admin.site.urls),
    path('s/<int:recipe_id>/', short_link)]
