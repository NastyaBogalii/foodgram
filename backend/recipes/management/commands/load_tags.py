from recipes.models import Tag

from .load_data import BaseImportCommand


class ImportTagsCommand(BaseImportCommand):
    help = 'Импорт тегов из JSON-файла'
    model_class = Tag
