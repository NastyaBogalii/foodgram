from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Count
from django.utils.safestring import mark_safe
from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingList, Subscription, Tag, User)


class CountMixin:
    list_display = ['recipes_count']
    recipe_relation_field = None

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(
            recipes_count=Count(self.recipe_relation_field, distinct=True))

    @admin.display(description='Рецепты', ordering='recipes_count')
    def recipes_count(self, obj):
        return getattr(obj, 'recipes_count', 0)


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
    filter_field = 'subscriptions'


class HasFollowersFilter(BaseHasFilter):
    title = 'Есть подписчики'
    parameter_name = 'has_followers'
    filter_field = 'author_subscriptions'


@admin.register(User)
class UserAdmin(CountMixin, UserAdmin):
    list_display = [
        'id', 'username', 'full_name', 'email',
        'avatar_preview', 'subscriptions_count', 'followers_count',
        *CountMixin.list_display]

    search_fields = ['username', 'email', 'first_name', 'last_name']
    list_filter = [
        'is_staff', 'is_active', HasRecipesFilter,
        HasSubscriptionsFilter, HasFollowersFilter]

    def get_annotations(self):
        return {
            'subscriptions_count': Count('subscriptions', distinct=True),
            'followers_count': Count('author_subscriptions', distinct=True)}

    @admin.display(description='ФИО', ordering='first_name')
    def full_name(self, user):
        return f'{user.first_name} {user.last_name}'

    @admin.display(description='Аватар')
    def avatar_preview(self, user):
        if user.avatar:
            return mark_safe(
                f'<img src="{user.avatar.url}" '
                'style="width: 40px; height: 40px; border-radius: 50%;">'
            )
        return ''

    @admin.display(description='Подписки')
    def subscriptions_count(self, user):
        return user.subscriber_subscriptions.count()
    subscriptions_count.admin_order_field = 'subscriptions_count'

    @admin.display(description='Подписчики')
    def followers_count(self, user):
        return user.author_subscriptions.count()
    followers_count.admin_order_field = 'followers_count'

    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Личная информация', {
            'fields': ('first_name', 'last_name', 'email', 'avatar')
        }),
        ('Права доступа', {
            'fields': ('is_staff', 'is_active', 'groups', 'user_permissions')
        }),
    )


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin, CountMixin):
    list_display = ['id', 'name', 'slug', *CountMixin.list_display]
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}
    recipe_relation_field = 'recipe'


class RecipeIngredientInline(admin.TabularInline):
    model = RecipeIngredient
    extra = 1
    fields = ['ingredient', 'amount']


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin, CountMixin):
    list_display = ['id', 'name', 'measurement_unit', *CountMixin.list_display]
    search_fields = ['name', 'measurement_unit']
    list_filter = ['measurement_unit', HasRecipesFilter]
    recipe_relation_field = 'recipe_ingredients'


class CookingTimeFilter(admin.SimpleListFilter):
    title = 'Время приготовления'
    parameter_name = 'cooking_time'

    def lookups(self, request, model_admin):
        unique_cooking_times = Recipe.objects.order_by(
            'cooking_time').values_list('cooking_time', flat=True).distinct()

        if unique_cooking_times.count() < 3:
            return []

        sorted_times = list(unique_cooking_times)
        n = len(sorted_times)

        fast_threshold = sorted_times[n // 3]
        medium_threshold = sorted_times[2 * n // 3]

        fast_count = sum(t <= fast_threshold for t in sorted_times)
        medium_count = sum(
            fast_threshold < t <= medium_threshold
            for t in sorted_times
        )
        long_count = n - fast_count - medium_count

        self.thresholds = {
            'fast': (0, fast_threshold),
            'medium': (fast_threshold + 1, medium_threshold),
            'long': (medium_threshold + 1, 9999)
        }

        return [
            ('fast', f'Быстрые (≤{fast_threshold} мин) ({fast_count})'),
            ('medium',
                f'Средние ({fast_threshold + 1} – {medium_threshold} '
                f'мин) ({medium_count})'),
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
        'id', 'name', 'cooking_time', 'author',
        'favorites_count', 'ingredients_list', 'tags_list', 'image_preview'
    ]
    search_fields = [
        'name', 'author__username',
        'tags__name', 'ingredients__name'
    ]
    list_filter = ['tags', 'author', CookingTimeFilter]

    @admin.display(description='В избранном')
    def favorites_count(self, recipe):
        return recipe.favorites.count()

    @admin.display(description='Ингредиенты')
    def ingredients_list(self, recipe):
        return '<br>'.join(
            (f'{ir.ingredient.name} ({ir.ingredient.measurement_unit}) '
             f'— {ir.amount}')
            for ir in recipe.recipe_ingredients.select_related(
                'ingredient').all())

    @admin.display(description='Теги')
    def tags_list(self, recipe):
        return mark_safe('<br>'.join(tag.name for tag in recipe.tags.all()))

    @admin.display(description='Изображение')
    def image_preview(self, recipe):
        if recipe.image:
            return (
                f'<img src="{recipe.image.url}" '
                'style="width: 50px; height: 50px; object-fit: cover;">')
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
    filter_horizontal = ('ingredients', 'tags')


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
