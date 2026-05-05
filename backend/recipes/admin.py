from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group
from django.db.models import Count
from django.utils.safestring import mark_safe

from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingList, Subscription, Tag, User)


class CountMixin:
    list_display = ['get_recipes_count']

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            _recipes_count=Count('recipes', distinct=True)
        )

    @admin.display(description='Рецепты', ordering='_recipes_count')
    def get_recipes_count(self, obj):
        return obj._recipes_count


class BaseHasFilter(admin.SimpleListFilter):
    LOOKUPS = [('yes', 'Да'), ('no', 'Нет')]

    def lookups(self, request, model_admin):
        return self.LOOKUPS

    def queryset(self, request, queryset):
        value = self.value()
        if value == 'yes':
            return queryset.filter(**{f'{self.filter_field}__isnull': False}
                                   ).distinct()
        elif value == 'no':
            return queryset.filter(**{f'{self.filter_field}__isnull': True})
        return queryset


class HasRecipesFilter(BaseHasFilter):
    title = 'Есть рецепты'
    parameter_name = 'has_recipes'
    filter_field = 'recipes'


class HasSubscriptionsFilter(BaseHasFilter):
    title = 'Есть подписки'
    parameter_name = 'has_subscriptions'
    filter_field = 'subscriber_subscriptions'


class HasFollowersFilter(BaseHasFilter):
    title = 'Есть подписчики'
    parameter_name = 'has_followers'
    filter_field = 'author_subscriptions'


@admin.register(User)
class UserAdmin(CountMixin, UserAdmin):
    list_display = [
        'id', 'username', 'full_name', 'email',
        'avatar_preview', 'subscriptions_count', 'followers_count',
        *CountMixin.list_display
    ]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    list_filter = [
        'is_staff', 'is_active', HasRecipesFilter,
        HasSubscriptionsFilter, HasFollowersFilter
    ]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            subscriptions_count=Count('subscriber_subscriptions',
                                      distinct=True),
            followers_count=Count('author_subscriptions', distinct=True))

    @admin.display(description='ФИО', ordering='first_name')
    def full_name(self, user):
        return f'{user.first_name} {user.last_name}'

    @admin.display(description='Аватар')
    def avatar_preview(self, user):
        if user.avatar:
            return mark_safe(
                f'<a href="{user.avatar.url}" target="_blank">'
                f'<img src="{user.avatar.url}" '
                f'style="width: 40px; height: 40px; border-radius: 50%; '
                f'cursor: pointer; object-fit: cover;" ')
        return ''

    @admin.display(description='Подписки', ordering='subscriptions_count')
    def subscriptions_count(self, user):
        return user.subscriber_subscriptions.count()

    @admin.display(description='Подписчики', ordering='followers_count')
    def followers_count(self, user):
        return user.author_subscriptions.count()

    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Личная информация', {
            'fields': ('first_name', 'last_name', 'email', 'avatar')
        }),
        ('Права доступа', {
            'fields': ('is_staff', 'is_active')
        }),
    )


@admin.register(Tag)
class TagAdmin(CountMixin, admin.ModelAdmin):
    list_display = ['id', 'name', 'slug', *CountMixin.list_display]
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1
    fields = ['ingredient', 'amount', 'display_measurement_unit']
    readonly_fields = ['display_measurement_unit']

    @admin.display(description='Ед. изм.')
    def display_measurement_unit(self, instance):
        if instance.ingredient and instance.ingredient.measurement_unit:
            return instance.ingredient.measurement_unit
        return '—'

    def get_formset(self, request, obj=None, **kwargs):
        formset = super().get_formset(request, obj, **kwargs)
        formset.form.base_fields['ingredient'].label = 'Ингредиент'
        return formset

    class Media:
        js = ('admin/js/recipe_ingredient.js',)


@admin.register(Ingredient)
class IngredientAdmin(CountMixin, admin.ModelAdmin):
    list_display = ['id', 'name', 'measurement_unit', *CountMixin.list_display]
    search_fields = ['name', 'measurement_unit']
    list_filter = ['measurement_unit', HasRecipesFilter]


class CookingTimeFilter(admin.SimpleListFilter):
    title = 'Время приготовления'
    parameter_name = 'cooking_time'

    def lookups(self, request, model_admin):
        unique_cooking_times_qs = (
            Recipe.objects
            .order_by('cooking_time')
            .values_list('cooking_time', flat=True)
            .distinct()
        )

        if unique_cooking_times_qs.count() < 3:
            return []

        unique_cooking_times = list(unique_cooking_times_qs)
        n = len(unique_cooking_times)

        fast_threshold = unique_cooking_times[n // 3]
        medium_threshold = unique_cooking_times[2 * n // 3]
        max_cooking_time = unique_cooking_times[-1]

        fast_count = sum(t <= fast_threshold for t in unique_cooking_times)
        medium_count = sum(
            fast_threshold < t <= medium_threshold for
            t in unique_cooking_times)
        long_count = n - fast_count - medium_count

        self.thresholds = {
            'fast': (0, fast_threshold),
            'medium': (fast_threshold + 1, medium_threshold),
            'long': (medium_threshold + 1, max_cooking_time)
        }

        return [
            ('fast', f'Быстрые (≤{fast_threshold} мин) ({fast_count})'),
            ('medium', f'Средние ({fast_threshold + 1}–{medium_threshold} мин)'
                       f' ({medium_count})'),
            ('long', f'Долгие (> {medium_threshold} мин) ({long_count})')
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value in self.thresholds:
            return queryset.filter(cooking_time__range=self.thresholds[value])
        return queryset


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'name', 'cooking_time_display', 'author_display',
        'favorites_count', 'ingredients_list', 'tags_list', 'image_preview'
    ]
    search_fields = [
        'name', 'author__username',
        'tags__name', 'ingredients__name'
    ]
    list_filter = ['tags', 'author', CookingTimeFilter]

    @admin.display(description='Автор')
    def author_display(self, recipe):
        return recipe.author.username

    @admin.display(description='Время (мин)', ordering='cooking_time')
    def cooking_time_display(self, recipe):
        return recipe.cooking_time

    @admin.display(description='В избранном')
    def favorites_count(self, recipe):
        return recipe.favorites.count()

    @admin.display(description='Ингредиенты')
    def ingredients_list(self, recipe):
        ingredients = recipe.ingredient_recipes.select_related(
            'ingredient').all()
        formatted_ingredients = []
        for ir in ingredients:
            ingredient = ir.ingredient
            formatted_ingredients.append(
                f'{ingredient.name} — {ir.amount} '
                f'{ingredient.measurement_unit}')
        return '\n'.join(formatted_ingredients)

    @admin.display(description='Теги')
    def tags_list(self, recipe):
        return mark_safe('<br>'.join(tag.name for tag in recipe.tags.all()))

    @admin.display(description='Изображение')
    def image_preview(self, recipe):
        if recipe.image:
            return mark_safe(
                f'<a href="{recipe.image.url}" target="_blank">'
                f'<img src="{recipe.image.url}" '
                f'style="width: 40px; height: 40px; border-radius: 50%; '
                f'cursor: pointer; object-fit: cover;" ')
        return ''

    inlines = [RecipeIngredientInline]
    fieldsets = (
        ('Основная информация', {
            'fields': ('author', 'name', 'text', 'image', 'cooking_time')
        }),
        ('Теги и ингредиенты', {
            'fields': ('tags',)
        }),
    )
    filter_horizontal = ('tags',)


@admin.register(RecipeIngredient)
class RecipeIngredientAdmin(admin.ModelAdmin):
    list_display = ['id', 'ingredient', 'recipe', 'amount']
    search_fields = ['ingredient__name', 'recipe__name']
    list_filter = ['ingredient']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'subscriber', 'author')
    search_fields = ('subscriber__username', 'author__username')
    list_filter = ('subscriber',)
    readonly_fields = ('id',)


class UserRecipeRelationAdmin(admin.ModelAdmin):
    search_fields = ('user__username', 'recipe__name')
    list_display = ('id', 'user', 'recipe')
    list_filter = ('user',)
    readonly_fields = ('id',)


admin.site.register(Favorite, UserRecipeRelationAdmin)
admin.site.register(ShoppingList, UserRecipeRelationAdmin)
admin.site.unregister(Group)
