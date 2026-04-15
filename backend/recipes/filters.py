from recipes.models import Ingredient, Recipe, Tag
from django_filters import rest_framework as filters


class RecipeFilter(filters.FilterSet):
    is_favorited = filters.BooleanFilter(
        method='filter_is_favorited',
        label='В избранном'
    )
    is_in_shopping_cart = filters.BooleanFilter(
        method='filter_is_in_shopping_cart',
        label='В списке покупок'
    )
    author = filters.NumberFilter(
        field_name='author__id',
        lookup_expr='exact',
        label='Автор (ID)'
    )
    tags = filters.ModelMultipleChoiceFilter(
        queryset=Tag.objects.all(),
        field_name='tags__slug',
        to_field_name='slug',
        conjoined=False,
        label='Теги'
    )

    class Meta:
        model = Recipe
        fields = ['is_favorited', 'is_in_shopping_cart', 'author', 'tags']

    def filter_is_favorited(self, recipes, name, value):
        if not self.request.user or not self.request.user.is_authenticated:
            return recipes.none() if value else recipes
        if value:
            return recipes.filter(favorites__user=self.request.user)
        return recipes

    def filter_is_in_shopping_cart(self, recipes, name, value):
        if not self.request.user or not self.request.user.is_authenticated:
            return recipes.none() if value else recipes
        if value:
            return recipes.filter(
                shopping_list__user=self.request.user)
        return recipes


class IngredientSearchFilter(filters.FilterSet):
    name = filters.CharFilter(method='filter_name_icontains')

    class Meta:
        model = Ingredient
        fields = ['name']

    def filter_name_icontains(self, ingredients, name, search_value):
        search_value = search_value.strip().lower()
        if not search_value:
            return ingredients
        if len(search_value) < 2:
            return ingredients.none()
        return ingredients.filter(
            name__istartswith=search_value).order_by('name')
