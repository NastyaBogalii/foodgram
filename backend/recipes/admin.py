from django.contrib import admin
from django.contrib.auth.admin import UserAdmin
from django.db.models import Count
from django.utils.html import format_html
from django.utils.safestring import mark_safe
from recipes.models import (Ingredient, IngredientRecipe, Recipe, Subscription,
                            Tag, User, UserFavorites, UserShoppingList)


@admin.register(User)
class UserAdmin(UserAdmin):
    list_display = [
        'id', 'username', 'full_name', 'email',
        'avatar_preview', 'recipes_count', 'subscriptions_count',
        'followers_count'
    ]
    search_fields = ['username', 'email', 'first_name', 'last_name']
    list_filter = [
        'is_staff', 'is_active',
        'has_recipes', 'has_subscriptions', 'has_followers'
    ]

    @admin.display(description='ФИО')
    def full_name(self, user):
        return f'{user.first_name} {user.last_name}'

    full_name.admin_order_field = 'first_name'

    @admin.display(description='Аватар')
    def avatar_preview(self, user):
        if user.avatar:
            return format_html(
                '<img '
                'src="{}" '
                'style="width: 40px; height: 40px; border-radius: 50%;"'
                '>',
                user.avatar.url)
        return 'Нет аватара'

    @admin.display(description='Количество рецептов')
    def recipes_count(self, user):
        return user.recipes.count()
    recipes_count.admin_order_field = 'recipe_count'

    @admin.display(description='Количество подписок')
    def subscriptions_count(self, user):
        return user.subscriptions.count()
    subscriptions_count.admin_order_field = 'subscriptions_count'

    @admin.display(description='Количество подписчиков')
    def followers_count(self, user):
        return user.author_subscriptions.count()
    followers_count.admin_order_field = 'followers_count'

    @admin.display(boolean=True, description='Есть рецепты')
    def has_recipes(self, user):
        return user.recipes.exists()

    @admin.display(boolean=True, description='Есть подписки')
    def has_subscriptions(self, user):
        return user.subscriptions.exists()

    has_subscriptions.admin_order_field = 'has_subscriptions'

    @admin.display(boolean=True, description='Есть подписчики')
    def has_followers(self, user):
        return user.author_subscriptions.exists()
    has_followers.admin_order_field = 'has_followers'

    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Личная информация', {
            'fields': ('first_name', 'last_name', 'email', 'avatar')
        }),
        ('Права доступа', {
            'fields': ('is_staff', 'is_active', 'groups', 'user_permissions')
        }),
    )

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(
            recipe_count=Count('recipes', distinct=True),
            subscriptions_count=Count('subscriptions', distinct=True),
            followers_count=Count('author_subscriptions', distinct=True)
        )


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'slug', 'recipes_count']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}

    @admin.display(description='Количество рецептов')
    def recipes_count(self, tag):
        return tag.recipes.count()
    recipes_count.admin_order_field = 'recipes_count'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(recipes_count=Count('recipes'))


class IngredientRecipeInline(admin.TabularInline):
    model = IngredientRecipe
    extra = 1
    fields = ['ingredient', 'amount']


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ['id', 'name', 'measurement_unit', 'recipes_count']
    search_fields = ['name', 'measurement_unit']
    list_filter = ['measurement_unit', 'has_recipes']

    @admin.display(description='Количество рецептов')
    def recipes_count(self, ingredient):
        return ingredient.ingredientrecipe_set.count()
    recipes_count.admin_order_field = 'recipes_count'

    @admin.display(boolean=True, description='Есть в рецептах')
    def has_recipes(self, ingredient):
        return ingredient.ingredientrecipe_set.exists()
    has_recipes.admin_order_field = 'has_recipes'

    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.annotate(
            recipes_count=Count('ingredientrecipe'),
            has_recipes=Count('ingredientrecipe')
        )


class CookingTimeFilter(admin.SimpleListFilter):
    title = 'Время приготовления'
    parameter_name = 'cooking_time'

    def lookups(self, request, model_admin):
        cooking_times = list(Recipe.objects.values_list(
            'cooking_time', flat=True))
        if not cooking_times:
            return [
                ('fast', 'Быстрые (<15 мин)'),
                ('medium', 'Средние (15–60 мин)'),
                ('long', 'Долгие (>60 мин)')
            ]
        sorted_times = sorted(cooking_times)
        n = len(sorted_times)
        fast_threshold = sorted_times[n // 3]
        medium_threshold = sorted_times[2 * n // 3]

        fast_count = sum(1 for t in cooking_times if t <= fast_threshold)
        medium_count = sum(1 for t in cooking_times
                           if fast_threshold < t <= medium_threshold)
        long_count = n - fast_count - medium_count

        return [
            ('fast', f'Быстрые (≤{fast_threshold} мин) ({fast_count})'),
            ('medium', (
                f'Средние ({fast_threshold + 1}–{medium_threshold} мин) '
                f'({medium_count})')),
            ('long', f'Долгие (> {medium_threshold} мин) ({long_count})')]

    def queryset(self, request, queryset):
        value = self.value()
        if value == 'fast':
            cooking_times = list(Recipe.objects.values_list(
                'cooking_time', flat=True))
            if cooking_times:
                sorted_times = sorted(cooking_times)
                n = len(sorted_times)
                fast_threshold = sorted_times[n // 3]
                return queryset.filter(cooking_time__lte=fast_threshold)
        elif value == 'medium':
            cooking_times = list(Recipe.objects.values_list(
                'cooking_time', flat=True))
            if cooking_times:
                sorted_times = sorted(cooking_times)
                n = len(sorted_times)
                fast_threshold = sorted_times[n // 3]
                medium_threshold = sorted_times[2 * n // 3]
                return queryset.filter(
                    cooking_time__gt=fast_threshold,
                    cooking_time__lte=medium_threshold)
        elif value == 'long':
            cooking_times = list(Recipe.objects.values_list(
                'cooking_time', flat=True))
            if cooking_times:
                sorted_times = sorted(cooking_times)
                n = len(sorted_times)
                medium_threshold = sorted_times[2 * n // 3]
                return queryset.filter(cooking_time__gt=medium_threshold)
        return queryset


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = [
        'id', 'name', 'cooking_time', 'author',
        'favorites_count', 'ingredients_list', 'tags_list', 'image_preview'
    ]
    search_fields = [
        'name', 'author__username',
        'tags__name', 'ingredientrecipe__ingredient__name'
    ]
    list_filter = ['tags', 'author', CookingTimeFilter]

    @admin.display(description='В избранном')
    def favorites_count(self, recipe):
        return recipe.favorites.count()

    @mark_safe
    @admin.display(description='Ингредиенты')
    def ingredients_list(self, recipe):
        ingredient_recipes = recipe.ingredientrecipe_set.select_related(
            'ingredient').all()
        if not ingredient_recipes:
            return 'Нет ингредиентов'
        items = []
        for ir in ingredient_recipes:
            ingredient = ir.ingredient
            items.append(
                f'{ingredient.name} ({ingredient.measurement_unit}) '
                f'— {ir.amount}'
            )
        return format_html('<br>'.join(items))

    @mark_safe
    @admin.display(description='Теги')
    def tags_list(self, recipe):
        tags = recipe.tags.all()
        if not tags:
            return 'Нет тегов'
        return format_html(', '.join([tag.name for tag in tags]))

    @mark_safe
    @admin.display(description='Изображение')
    def image_preview(self, recipe):
        if recipe.image:
            img_template = (
                '<img src="{}" '
                'style="width: 50px; height: 50px; object-fit: cover;">')
            return format_html(img_template, recipe.image.url)
        return 'Нет изображения'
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
    list_display = ('id', 'user_display', 'following_display', 'created_at ')
    search_fields = ('author__username', 'subscriber__username')
    list_filter = ('user',)
    readonly_fields = ('id',)

    @admin.display(description='Кто подписан')
    def user_display(self, follow):
        return follow.user.username

    @admin.display(description='На кого подписан')
    def following_display(self, follow):
        return follow.following.username

    user_display.admin_order_field = 'user__username'
    following_display.admin_order_field = 'following__username'


class BaseRecipeAdmin(admin.ModelAdmin):
    search_fields = ('user__username', 'recipe__name')
    list_display = ('id', 'user_display', 'recipe_display')
    list_filter = ('user',)
    readonly_fields = ('id',)

    @admin.display(description=('Пользователь'))
    def user_display(self, obj):
        return obj.user.username

    @admin.display(description=('Рецепт'))
    def recipe_display(self, obj):
        return obj.recipe.name

    recipe_display.admin_order_field = 'recipe__name'
    user_display.admin_order_field = 'user__username'


admin.site.register(UserFavorites, BaseRecipeAdmin)
admin.site.register(UserShoppingList, BaseRecipeAdmin)
