from commands.load_data import BaseImportCommand
from recipes.models import Tag


class ImportTagsCommand(BaseImportCommand):
    help = 'Импорт тегов из JSON-файла'
    model_class = Tag
