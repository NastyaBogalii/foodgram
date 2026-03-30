import json
import csv
from pathlib import Path

from django.apps import apps
from django.conf import settings
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Импорт ингредиентов из JSON и CSV файлов'
    MODELS_MAP = {
        'ingredients': apps.get_model('api', 'Ingredient')
    }

    def add_arguments(self, parser):
        parser.add_argument(
            '--data_type',
            type=str,
            required=True,
            choices=['ingredients'],
            help='Тип данных для загрузки (ingredients)'
        )
        parser.add_argument(
            '--format',
            type=str,
            default='json',
            choices=['json', 'csv'],
            help='Формат файла (json или csv, по умолчанию: json)'
        )

    def handle(self, *args, **kwargs):
        data_type = kwargs['data_type']
        file_format = kwargs['format']
        file_path = (
            Path(settings.BASE_DIR
                 ).parent / 'data' / f'{data_type}.{file_format}')

        try:
            if file_format == 'json':
                data = self._load_json(file_path)
            elif file_format == 'csv':
                data = self._load_csv(file_path)
            else:
                raise ValueError(f'Неподдерживаемый формат: {file_format}')

            model = self.MODELS_MAP.get(data_type)
            created = model.objects.bulk_create(
                (model(**item) for item in data),
                ignore_conflicts=True
            )

            self.stdout.write(
                self.style.SUCCESS(
                    f'Добавлено {len(created)} ингредиентов '
                    f'из файла "{file_path}"'
                )
            )

        except Exception as e:
            self.stderr.write(
                self.style.ERROR(f'Произошла ошибка: {e}, в файле {file_path}')
            )

    def load_json(self, file_path):
        with open(file_path, encoding='utf-8') as file:
            return json.load(file)

    def load_csv(self, file_path):
        with open(file_path, encoding='utf-8', newline='') as file:
            reader = csv.DictReader(file)
            data = []
            for row in reader:
                processed_row = {}
                for key, value in row.items():
                    processed_key = key.strip().lower()
                    processed_row[processed_key] = value.strip()
                data.append(processed_row)
            return data
