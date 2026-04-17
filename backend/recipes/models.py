from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator
from django.db import models
from django.utils.translation import ngettext

from recipes.constants import (EMAIL_MAX_LENGTH, USER_MAX_LENGTH,
                               INGREDIENT_MAX_LENGTH_NAME, TAG_MAX_LENGTH,
                               MIN_COOKING_TIME, RECIPE_MAX_LENGTH,
                               INGREDIENT_MAX_LENGTH_MEASURE_UNIT,
                               MIN_INGREDIENT_AMOUNT)


def get_cooking_time_min_message(min_value):
    minute_form = ngettext('минута', 'минуты', min_value)
    if min_value >= 5:
        minute_form = 'минут'
    return f'Время приготовления меньше {min_value} {minute_form}'


def get_amount_min_message(min_value):
    return f'Количество может быть только больше {min_value}'


class User(AbstractUser):

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ('username', 'first_name', 'last_name')

    username = models.CharField(
        'Никнейм ', max_length=USER_MAX_LENGTH,
        unique=True, validators=[
            UnicodeUsernameValidator()
        ])
    first_name = models.CharField('Имя', max_length=USER_MAX_LENGTH)
    last_name = models.CharField('Фамилия', max_length=USER_MAX_LENGTH)
    email = models.EmailField(
        'Электронная почта', unique=True, max_length=EMAIL_MAX_LENGTH)
    avatar = models.ImageField(
        'Аватарка', upload_to='backend/api/images')

    class Meta:
        ordering = ('username',)
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return (f'Никнейм - {self.username} пользователя '
                f'{self.first_name} {self.last_name}')


class Tag(models.Model):
    name = models.CharField(
        'Tэг', max_length=TAG_MAX_LENGTH, unique=True)
    slug = models.SlugField(
        'Идентификатор', max_length=TAG_MAX_LENGTH,
        unique=True, blank=True, null=True, )

    class Meta:
        ordering = ('name',)
        verbose_name = 'Тэг'
        verbose_name_plural = 'Тэги'

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    name = models.CharField(
        'Название', max_length=INGREDIENT_MAX_LENGTH_NAME)
    measurement_unit = models.CharField(
        'Единицы измерения', max_length=INGREDIENT_MAX_LENGTH_MEASURE_UNIT)

    class Meta:
        ordering = ('name',)
        verbose_name = 'Продукт'
        verbose_name_plural = 'Продукты'

    def __str__(self):
        return self.name


class Recipe(models.Model):
    name = models.CharField(
        'Название', max_length=RECIPE_MAX_LENGTH)
    text = models.TextField('Текст')
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='Автор')
    image = models.ImageField(
        'Изображение', upload_to='backend/api/images')
    ingredients = models.ManyToManyField(
        Ingredient, through='IngredientRecipe', verbose_name='Ингредиенты')
    tags = models.ManyToManyField(
        Tag, verbose_name='Тэги')
    cooking_time = models.PositiveSmallIntegerField(
        'Время приготовления',
        validators=[MinValueValidator(MIN_COOKING_TIME,
                                      message=get_cooking_time_min_message(
                                          MIN_COOKING_TIME))]
    )
    created_at = models.DateTimeField(
        auto_now_add=True, verbose_name='Дата создания')

    class Meta:
        ordering = ('-created_at',)
        verbose_name = 'Рецепт'
        verbose_name_plural = 'Рецепты'
        default_related_name = 'recipes'

    def __str__(self):
        return f'Рецепт автора - {self.author.username}'


class RecipeIngredient(models.Model):
    ingredient = models.ForeignKey(
        'Продукт', Ingredient, on_delete=models.CASCADE)
    recipe = models.ForeignKey('Рецепт', Recipe, on_delete=models.CASCADE)
    amount = models.PositiveSmallIntegerField(
        'Количество',
        validators=[MinValueValidator(MIN_INGREDIENT_AMOUNT,
                    message=get_amount_min_message(MIN_INGREDIENT_AMOUNT))]
    )

    class Meta:
        default_related_name = 'recipe_ingredients'
        verbose_name = 'Продукт в рецепте'
        verbose_name_plural = 'Продукты в рецепте'

    def __str__(self):
        return (f'Продукт - {self.ingredient.name} в '
                f'рецепте - {self.recipe.name}')


class Subscription(models.Model):
    subscriber = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscriber_subscriptions',
        verbose_name='Подписчик'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='author_subscriptions',
        verbose_name='Автор'
    )

    class Meta:
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'
        constraints = [
            models.UniqueConstraint(
                fields=['subscriber', 'author'],
                name='unique_subscription'
            )
        ]

    def __str__(self):
        return (f'Пользователь {self.subscriber.username} подписался на '
                f'автора {self.author.username}, время подписки ')

    def clean(self):
        if self.subscriber == self.author:
            raise ValidationError('Нельзя подписаться на самого себя.')


class BaseUserRecipeModel(models.Model):
    user = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='Пользователь')
    recipe = models.ForeignKey(
        Recipe, on_delete=models.CASCADE, verbose_name='Рецепт')

    class Meta:
        abstract = True
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'recipe'],
                name='%(class)s_unique_user_recipe')]
        default_related_name = '%(class)s'


class Favorite(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Избранный рецепт пользователя'
        verbose_name_plural = 'Избранные рецепты пользователя'

    def __str__(self):
        return (f'Рецепт "{self.recipe.title}" в избранных '
                f'у пользователя {self.user.username}')


class ShoppingList(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Список покупок'
        verbose_name_plural = 'Списки покупок'

    def __str__(self):
        return (f'Рецепт "{self.recipe.title}" в списке покупок '
                f'пользователя {self.user.username}')
