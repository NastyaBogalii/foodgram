from commands.load_data import BaseImportCommand
from recipes.models import Ingredient


class ImportIngredientsCommand(BaseImportCommand):
    help = 'Импорт ингредиентов из JSON-файла'
    model_class = Ingredient
