import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.utils.translation import ngettext


class BaseImportCommand(BaseCommand):
    model_class = None

    def handle(self, *args, **kwargs):
        try:
            model = self.model_class
            data_type = model.__name__.lower()
            file_path = Path(
                settings.BASE_DIR).parent / 'data' / f'{data_type}.json'

            with open(file_path, encoding='utf-8') as file:
                created = model.objects.bulk_create(
                    (model(**item) for item in json.load(file)),
                    ignore_conflicts=True)

            count = len(created)
            object_word = ngettext('объект', 'объектов', count)

            self.stdout.write(
                self.style.SUCCESS(
                    f'Добавлено {count} {object_word} из файла "{file_path}"'))

        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Произошла ошибка: {e}, в файле {file_path}')
            )
