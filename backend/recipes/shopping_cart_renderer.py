from datetime import datetime

from django.template import loader


def render_shopping_cart(ingredient_dict, recipes):
    context = {
        'date': datetime.now().strftime('%d.%m.%Y'),
        'ingredients': [
            {
                'name': name.capitalize(),
                'amount': data['amount'],
                'unit': data['unit']
            }
            for name, data in ingredient_dict.items()
        ],
        'recipes': [
            {
                'title': recipe.name,
                'author': recipe.author.username,
                'tags': [tag.name for tag in recipe.tags.all()]
            }
            for recipe in recipes
        ]
    }

    template_string = '''
Список покупок
Дата составления: {{ date }}

Продукты:
{% for ingredient in ingredients %}
{{ forloop.counter }}. {{ ingredient.name }} — {{ ingredient.amount }} {{ ingredient.unit }}
{% endfor %}

Рецепты, для которых нужны эти продукты:
{% for recipe in recipes %}
{{ forloop.counter }}. "{{ recipe.title }}" от {{ recipe.author }}
   Теги: {% for tag in recipe.tags %}{{ tag }}{% if not forloop.last %}, {% endif %}{% endfor %}
{% endfor %}
'''

    return loader.render_to_string(template_string, context)
import textwrap
