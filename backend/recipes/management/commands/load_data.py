import json
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand


class BaseImportCommand(BaseCommand):
    """Базовый класс для команд импорта данных из JSON-файлов."""

    MODELS_MAP = {
        'tags': apps.get_model('recipes', 'Tag'),
        'ingredients': apps.get_model('recipes', 'Ingredient')
    }

    def add_arguments(self, parser):
        parser.add_argument(
            '--data_type',
            type=str,
            required=True,
            choices=self.MODELS_MAP.keys(),
            help='Тип данных для загрузки (tags или ingredients)'
        )

    def handle(self, *args, **kwargs):
        try:
            data_type = kwargs['data_type']
            file_path = Path(
                settings.BASE_DIR).parent / 'data' / f'{data_type}.json'

            with open(file_path, encoding='utf-8') as file:
                data = json.load(file)

            model = self.MODELS_MAP[data_type]
            created = model.objects.bulk_create(
                (model(**item) for item in data),
                ignore_conflicts=True
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f'Добавлено {len(created)} объектов '
                    f'из файла "{file_path}"'
                )
            )

        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Произошла ошибка: {e}, в файле {file_path}')
            )


class ImportTagsCommand(BaseImportCommand):
    help = 'Импорт тегов из JSON-файла'

    def handle(self, *args, **kwargs):
        kwargs['data_type'] = 'tags'
        super().handle(*args, **kwargs)


class ImportIngredientsCommand(BaseImportCommand):
    help = 'Импорт ингредиентов из JSON-файла'

    def handle(self, *args, **kwargs):
        kwargs['data_type'] = 'ingredients'
        super().handle(*args, **kwargs)
