from recipes.models import Ingredient

from .load_data import BaseImportCommand


class ImportIngredientsCommand(BaseImportCommand):
    help = 'Импорт ингредиентов из JSON-файла'
    model_class = Ingredient
