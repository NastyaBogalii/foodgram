from api.models import (Ingredient, IngredientRecipe, Recipe, Subscription,
                        Tag, User, UserFavoritesModel, UserShoppingList)
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = [
        'username', 'email', 'first_name', 'last_name',
        'is_staff', 'is_active'
    ]
    search_fields = ['username', 'email']
    list_filter = ['is_staff', 'is_active']
    fieldsets = (
        (None, {'fields': ('username', 'password')}),
        ('Личная информация', {'fields': ('first_name', 'last_name',
                                          'email', 'avatar')}),
        ('Права доступа', {'fields': ('is_staff', 'is_active',
                                      'groups', 'user_permissions')}),
    )


@admin.register(Tag)
class TagAdmin(admin.ModelAdmin):
    list_display = ['name', 'slug']
    search_fields = ['name', 'slug']
    prepopulated_fields = {'slug': ('name',)}


@admin.register(Ingredient)
class IngredientAdmin(admin.ModelAdmin):
    list_display = ['name', 'measurement_unit']
    search_fields = ['name']


class IngredientRecipeInline(admin.TabularInline):
    model = IngredientRecipe
    extra = 1
    fields = ['ingredient', 'amount']


@admin.register(Recipe)
class RecipeAdmin(admin.ModelAdmin):
    list_display = ['name', 'author', 'get_favorites_count']
    search_fields = ['name', 'author__username']
    list_filter = ['tags', 'author']

    def get_favorites_count(self, obj):
        return obj.favorites.count()
    get_favorites_count.short_description = 'Число добавлений в избранное'

    inlines = [IngredientRecipeInline]
    fieldsets = (
        ('Основная информация', {
            'fields': ('author', 'name', 'text', 'image', 'cooking_time')
        }),
        ('Ингредиенты и теги', {
            'fields': ('ingredients', 'tags')
        }),
    )


@admin.register(IngredientRecipe)
class IngredientRecipeAdmin(admin.ModelAdmin):
    list_display = ['ingredient', 'recipe', 'amount']
    search_fields = ['ingredient__name', 'recipe__name']
    list_filter = ['ingredient']


@admin.register(Subscription)
class SubscriptionAdmin(admin.ModelAdmin):
    list_display = ['subscriber', 'author', 'created_at']
    search_fields = ['subscriber__username', 'author__username']
    list_filter = ['created_at']


@admin.register(UserFavoritesModel)
class UserFavoritesAdmin(admin.ModelAdmin):
    list_display = ['user', 'recipe']
    search_fields = ['user__username', 'recipe__name']
    list_filter = ['user']


@admin.register(UserShoppingList)
class UserShoppingListAdmin(admin.ModelAdmin):
    list_display = ['user', 'recipe']
    search_fields = ['user__username', 'recipe__name']
    list_filter = ['user']
