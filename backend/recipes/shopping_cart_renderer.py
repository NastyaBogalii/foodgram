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

    return loader.render_to_string('shopping_cart_template.txt', context)
