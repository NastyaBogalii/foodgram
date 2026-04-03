from api.views import (FoodgramUserViewSet, IngredientViewSet, RecipeViewSet,
                       TagViewSet)
from django.contrib import admin
from django.urls import include, path
from rest_framework.routers import DefaultRouter

router = DefaultRouter()
router.register('ingredients', IngredientViewSet, basename='ingredients')
router.register('recipes', RecipeViewSet, basename='recipes')
router.register('tags', TagViewSet, basename='tags')
router.register('users', FoodgramUserViewSet, basename='users')


urlpatterns = [
    path('api/auth/', include('djoser.urls')),
    path(
        'api/auth/',
        include('djoser.urls.authtoken'),
        name='api-token-auth'
    ),
    path('api/', include(router.urls)),
    path('admin/', admin.site.urls),
]
