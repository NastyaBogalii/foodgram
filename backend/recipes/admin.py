from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Count
from django.utils.safestring import mark_safe

from recipes.models import (Ingredient, IngredientRecipe, Recipe, Subscription,
                            Tag, User, Favorites, ShoppingList)


class BaseCountAdmin(admin.ModelAdmin):
    """Базовый класс для моделей с подсчётом связанных объектов"""
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        annotations = self.get_annotations()
        return qs.annotate(**annotations)

    def get_annotations(self):
        return {}

    @admin.display(description='Рецепты')
    def recipes_count(self, obj):
        if hasattr(obj, 'recipes_count'):
            return obj.recipes_count
        return 0
    recipes_count.admin_order_field = 'recipes_count'


class HasRecipesFilter(admin.SimpleListFilter):
    title = 'Есть рецепты'
    parameter_name = 'has_recipes'

    def lookups(self, request, model_admin):
        return [
            ('yes', 'Да'),
            ('no', 'Нет'),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value == 'yes':
            return queryset.filter(recipes__isnull=False).distinct()
        elif value == 'no':
            return queryset.filter(recipes__isnull=True)
        return queryset


class HasSubscriptionsFilter(admin.SimpleListFilter):
    title = 'Есть подписки'
    parameter_name = 'has_subscriptions'

    def lookups(self, request, model_admin):
        return [
            ('yes', 'Да'),
            ('no', 'Нет'),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value == 'yes':
            return queryset.filter(subscriptions__isnull=False).distinct()
        elif value == 'no':
            return queryset.filter(subscriptions__isnull=True)
        return queryset


class HasFollowersFilter(admin.SimpleListFilter):
    title = 'Есть подписчики'
    parameter_name = 'has_followers'

    def lookups(self, request, model_admin):
        return [
            ('yes', 'Да'),
            ('no', 'Нет'),
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value == 'yes':
            return queryset.filter(
                author_subscriptions__isnull=False).distinct()
        elif value == 'no':
            return queryset.filter(author_subscriptions__isnull=True)
        return queryset


@admin.register(BaseCountAdmin, User)
class UserAdmin(BaseCountAdmin, UserAdmin):
    list_display = [
        'id', 'username', 'full_name', 'email', 'recipes_count',
        'avatar_preview', 'subscriptions_count', 'followers_count']
    search_fields = ['username', 'email', 'first_name', 'last_name']
    list_filter = [
        'is_staff', 'is_active', HasRecipesFilter,
        HasSubscriptionsFilter, HasFollowersFilter]

    def get_annotations(self):
        return {
            'recipes_count': Count('recipes', distinct=True),
            'subscriptions_count': Count('subscriptions', distinct=True),
            'followers_count': Count('author_subscriptions', distinct=True)
        }

    @admin.display(description='ФИО', admin_order_field='first_name')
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
        return user.subscriptions.count()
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
class TagAdmin(BaseCountAdmin):
    list_display = ['id', 'name', 'slug', 'recipes_count']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}

    def get_annotations(self):
        return {'recipes_count': Count('recipes')}


class IngredientRecipeInline(admin.TabularInline):
    model = IngredientRecipe
    extra = 1
    fields = ['ingredient', 'amount']


@admin.register(Ingredient)
class IngredientAdmin(BaseCountAdmin):
    list_display = ['id', 'name', 'measurement_unit',
                    'recipes_count', 'has_recipes']
    search_fields = ['name', 'measurement_unit']
    list_filter = ['measurement_unit', HasRecipesFilter]

    def get_annotations(self):
        return {'recipes_count': Count('ingredientrecipes')}


class CookingTimeFilter(admin.SimpleListFilter):
    title = 'Время приготовления'
    parameter_name = 'cooking_time'

    def lookups(self, request, model_admin):
        unique_cooking_times = set(
            Recipe.objects.values_list('cooking_time', flat=True))

        if len(unique_cooking_times) < 3:
            return []

        sorted_times = sorted(unique_cooking_times)
        n = len(sorted_times)

        fast_threshold = sorted_times[n // 3]
        medium_threshold = sorted_times[2 * n // 3]

        fast_count = sum(t <= fast_threshold for t in unique_cooking_times)
        medium_count = sum(
            fast_threshold < t <= medium_threshold
            for t in unique_cooking_times)
        long_count = n - fast_count - medium_count
        self.thresholds = {
            'fast': (None, fast_threshold),
            'medium': (fast_threshold, medium_threshold),
            'long': (medium_threshold, None)
        }

        return [
            ('fast', f'Быстрые (≤{fast_threshold} мин) ({fast_count})'),
            ('medium', (
                f'Средние ({fast_threshold + 1} – {medium_threshold} '
                f'мин) ({medium_count})')),
            ('long', f'Долгие (> {medium_threshold} мин) ({long_count})')
        ]

    def queryset(self, request, queryset):
        value = self.value()
        if value and hasattr(self, 'thresholds') and value in self.thresholds:
            lower, upper = self.thresholds[value]
            if lower is None:
                return queryset.filter(cooking_time__lte=upper)
            elif upper is None:
                return queryset.filter(cooking_time__gt=lower)
            else:
                return queryset.filter(cooking_time__range=(lower + 1, upper))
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
        ingredient_recipes = recipe.ingredientrecipes.select_related(
            'ingredient').all()
        items = [
            (f'{ir.ingredient.name} ({ir.ingredient.measurement_unit}) '
             f'— {ir.amount}')
            for ir in ingredient_recipes
        ]
        return '<br>'.join(items)

    @admin.display(description='Теги')
    def tags_list(self, recipe):
        tags = recipe.tags.all()
        return ', '.join(tag.name for tag in tags)

    @admin.display(description='Изображение')
    def image_preview(self, recipe):
        if recipe.image:
            img_template = (
                '<img src="{}" '
                'style="width: 50px; height: 50px; object-fit: cover;">'
            )
            return img_template.format(recipe.image.url)
        return ''

    inlines = [IngredientRecipeInline]
    fieldsets = (
        ('Основная информация', {
            'fields': ('author', 'name', 'text', 'image', 'cooking_time')
        }),
    )
    filter_horizontal = ('ingredients',)

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.select_related('author').prefetch_related(
            'tags',
            'ingredientrecipe_set__ingredient'
        ).annotate(favorites_count=Count('favorites'))


@admin.register(IngredientRecipe)
class IngredientRecipeAdmin(admin.ModelAdmin):
    list_display = ['id', 'ingredient', 'recipe', 'amount']
    search_fields = ['ingredient__name', 'recipe__name']
    list_filter = ['ingredient']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'following', 'created_at')
    search_fields = ('author__username', 'subscriber__username')
    list_filter = ('user',)
    readonly_fields = ('id',)


class UserRecipeRelationAdmin(admin.ModelAdmin):
    search_fields = ('user__username', 'recipe__name')
    list_display = ('id', 'user', 'recipe')
    list_filter = ('user',)
    readonly_fields = ('id',)


admin.site.register(Favorites, UserRecipeRelationAdmin)
admin.site.register(ShoppingList, UserRecipeRelationAdmin)
