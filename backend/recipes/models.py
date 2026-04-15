from django.contrib.auth.models import AbstractUser
from django.contrib.auth.validators import UnicodeUsernameValidator
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models
from recipes.constants import (COOKING_TIME_MIN_MESSAGE, EMAIL_MAX_LENGTH,
                               INGREDIENT_MAX_LENGTH_MEASURE_UNIT,
                               INGREDIENT_MAX_LENGTH_NAME, MIN_AMOUNT_MESSAGE,
                               MIN_COOKING_TIME, RECIPE_MAX_LENGTH,
                               TAG_MAX_LENGTH, USER_MAX_LENGTH)

slug_validator = RegexValidator(
    regex=r'^[-a-zA-Z0-9_]+$',
    message='Поле slug может содержать только буквы, цифры и символы - _')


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
        ordering = ['username']
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return f'{self.first_name} {self.last_name}'


class Tag(models.Model):
    name = models.CharField(
        'Tэг', max_length=TAG_MAX_LENGTH, unique=True)
    slug = models.SlugField(
        'Идентификатор', max_length=TAG_MAX_LENGTH, unique=True,
        blank=True, null=True, validators=[slug_validator])

    class Meta:
        ordering = ['name']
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
        ordering = ['name']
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
                                      message=COOKING_TIME_MIN_MESSAGE)]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Рецепт'
        verbose_name_plural = 'Рецепты'
        default_related_name = 'recipes'

    def __str__(self):
        return f'Рецепт автора - {self.author.username}'


class IngredientRecipe(models.Model):
    ingredient = models.ForeignKey(
        'Продукт', Ingredient, related_name='recipes_through',
        on_delete=models.CASCADE)
    recipe = models.ForeignKey(
        'Рецепт', Recipe, related_name='ingredients_through',
        on_delete=models.CASCADE)
    amount = models.PositiveSmallIntegerField(
        'Количество продукта',
        validators=[MinValueValidator(MIN_COOKING_TIME,
                    message=MIN_AMOUNT_MESSAGE)]
    )

    class Meta:
        verbose_name = 'Продукт в рецепте'
        verbose_name_plural = 'Продукты в рецепте'

    def __str__(self):
        return (f'Продукт - {self.ingredient.name} в '
                f'рецепте - {self.recipe.name}')


class Subscription(models.Model):
    subscriber = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='subscriptions',
        verbose_name='Подписчик'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followed_by',
        verbose_name='Автор'
    )

    class Meta:
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'
        indexes = [
            models.Index(fields=['subscriber', 'author']),
        ]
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
                name='unique_user_recipe')]


class UserFavorites(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Избранный рецепт пользователя'
        verbose_name_plural = 'Избранные рецепты пользователя'
        default_related_name = 'favorites'

    def __str__(self):
        return f'Избранные рецепты пользователя {self.user.username}'


class UserShoppingList(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Список покупок'
        default_related_name = 'shopping_list'

    def __str__(self):
        return f'Список покупок пользователя {self.user.username}'
