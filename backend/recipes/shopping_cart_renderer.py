from datetime import datetime

from django.template import loader


def render_shopping_cart(ingredients, recipes):
    context = {
        'date': datetime.now().strftime('%d.%m.%Y'),
        'ingredients': ingredients,
        'recipes': recipes}

    return loader.render_to_string('shopping_cart_template.txt', context)
