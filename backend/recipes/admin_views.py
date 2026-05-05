from django.http import JsonResponse
from django.utils.decorators import method_decorator
from django.views import View
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_http_methods

from .models import Ingredient


@method_decorator(csrf_exempt, name='dispatch')
@method_decorator(require_http_methods(["GET"]), name='dispatch')
class GetMeasurementUnitView(View):
    """AJAX-эндпоинт для получения единицы измерения ингредиента."""

    def get(self, request, *args, **kwargs):
        ingredient_id = request.GET.get('ingredient_id')
        if not ingredient_id:
            return JsonResponse({'error': 'ingredient_id required'}, status=400)

        try:
            ingredient = Ingredient.objects.get(pk=ingredient_id)
            return JsonResponse({
                'measurement_unit': ingredient.measurement_unit
            })
        except Ingredient.DoesNotExist:
            return JsonResponse({'error': 'Ingredient not found'}, status=404)