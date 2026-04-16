import json
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand


class BaseImportCommand(BaseCommand):
    model_class = None

    def handle(self, *args, **kwargs):
        try:
            model = self.model_class
            if model is None:
                raise ValueError("Атрибут model_class не установлен в команде")
            data_type = model.__name__.lower()
            file_path = Path(
                settings.BASE_DIR).parent / 'data' / f'{data_type}.json'

            with open(file_path, encoding='utf-8') as file:
                created = model.objects.bulk_create(
                    (model(**item) for item in json.load(file)),
                    ignore_conflicts=True)

            count = len(created)
            if count % 10 == 1 and count % 100 != 11:
                object_word = 'объект'
            elif (2 <= count % 10 <= 4
                  and (count % 100 < 10 or count % 100 >= 20)):
                object_word = 'объекта'
            else:
                object_word = 'объектов'

            self.stdout.write(
                self.style.SUCCESS(
                    f'Добавлено {count} {object_word} из файла "{file_path}"'
                )
            )

        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Произошла ошибка: {e}, в файле {file_path}')
            )
