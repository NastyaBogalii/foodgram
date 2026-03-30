from django_filters import rest_framework as filters

from api.models import Ingredient, Recipe, Tag


class RecipeFilter(filters.FilterSet):
    is_favorited = filters.BooleanFilter(method='filter_is_favorited')
    is_in_shopping_cart = filters.BooleanFilter(
        method='filter_is_in_shopping_cart'
    )
    author = filters.NumberFilter(
        field_name='author__id',
        lookup_expr='exact'
    )
    tags = filters.ModelMultipleChoiceFilter(
        queryset=Tag.objects.only('id', 'slug'),
        field_name='tags__slug',
        to_field_name='slug',
    )

    class Meta:
        model = Recipe
        fields = ['is_favorited', 'is_in_shopping_cart', 'author', 'tags']

    def filter_is_favorited(self, queryset, name, value):
        if not self.request.user or not self.request.user.is_authenticated:
            return queryset.none() if value else queryset
        if value:
            return queryset.filter(favorites__user=self.request.user)
        return queryset

    def filter_is_in_shopping_cart(self, queryset, name, value):
        if not self.request.user or not self.request.user.is_authenticated:
            return queryset.none() if value else queryset
        if value:
            return queryset.filter(shopping_list__user=self.request.user)
        return queryset


class IngredientSearchFilter(filters.FilterSet):
    name = filters.CharFilter(method='filter_name_icontains')

    class Meta:
        model = Ingredient
        fields = ['name']

    def filter_name_icontains(self, queryset, name, value):
        value = value.strip().lower()

        if not value:
            return queryset

        if len(value) < 2:
            return queryset.none()

        return queryset.filter(
            name__icontains=value
        ).order_by('name')
