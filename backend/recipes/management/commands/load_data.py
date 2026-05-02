import json
from pathlib import Path

from django.core.management.base import BaseCommand


class BaseImportCommand(BaseCommand):
    model_class = None

    def handle(self, *args, **kwargs):
        try:
            model = self.model_class
            data_type = model.__name__.lower()
            file_path = Path('/app/data') / f'{data_type}s.json'

            with open(file_path, encoding='utf-8') as file:
                created = model.objects.bulk_create(
                    (model(**item) for item in json.load(file)),
                    ignore_conflicts=True)

            self.stdout.write(
                self.style.SUCCESS(
                    f'Количество успешно добавленных элементов из фикстуры '
                    f'{file_path.name}: {len(created)}'))


        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Произошла ошибка: {e}, в файле {file_path}')
            )
