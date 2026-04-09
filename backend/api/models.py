from api.constants import (EMAIL_MAX_LENGTH,
                           INGREDIENT_MAX_LENGTH_MEASURE_UNIT,
                           INGREDIENT_MAX_LENGTH_NAME, MIN_COOKING_TIME,
                           RECIPE_MAX_LENGTH, TAG_MAX_LENGTH, USER_MAX_LENGTH)
from django.contrib.auth.models import AbstractUser
from django.core.exceptions import ValidationError
from django.core.validators import MinValueValidator, RegexValidator
from django.db import models

username_validator = RegexValidator(
    regex=r'^[\w.@+-]+\Z',
    message='Username может содержать только буквы, цифры и символы @ . + - _'
)

slug_validator = RegexValidator(
    regex=r'^[-a-zA-Z0-9_]+$',
    message='Поле slug может содержать только буквы, цифры и символы - _'
)


class User(AbstractUser):

    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ('username', 'first_name', 'last_name')

    username = models.CharField(
        'Никнейм пользователя', max_length=USER_MAX_LENGTH,
        unique=True, validators=[username_validator])
    first_name = models.CharField('Имя', max_length=USER_MAX_LENGTH)
    last_name = models.CharField('Фамилия', max_length=USER_MAX_LENGTH)
    email = models.EmailField(
        'Электронная почта', unique=True, max_length=EMAIL_MAX_LENGTH)
    avatar = models.ImageField(
        'Аватарка', upload_to='backend/users/images')


class Tag(models.Model):
    name = models.CharField(
        'Tэг', max_length=TAG_MAX_LENGTH, unique=True)
    slug = models.SlugField(
        'Слаг', max_length=TAG_MAX_LENGTH, unique=True,
        blank=True, null=True, validators=[slug_validator])

    class Meta:
        verbose_name = 'Тэг'
        verbose_name_plural = 'Тэги'

    def __str__(self):
        return self.name


class Ingredient(models.Model):
    name = models.CharField(
        'Ингредиент', max_length=INGREDIENT_MAX_LENGTH_NAME, unique=True)
    measurement_unit = models.CharField(
        'Единицы измерения', max_length=INGREDIENT_MAX_LENGTH_MEASURE_UNIT,
        unique=True)

    class Meta:
        verbose_name = 'Ингредиент'
        verbose_name_plural = 'Ингредиенты'

    def __str__(self):
        return self.name


class Recipe(models.Model):
    name = models.CharField(
        'Рецепт', max_length=RECIPE_MAX_LENGTH, unique=True)
    text = models.TextField('Текст')
    author = models.ForeignKey(
        User, on_delete=models.CASCADE, verbose_name='Автор')
    image = models.ImageField(
        'Изображение', upload_to='backend/recipes/images')
    ingredients = models.ManyToManyField(
        Ingredient, through='IngredientRecipe', verbose_name='Ингредиенты')
    tags = models.ManyToManyField(
        Tag, verbose_name='Тэги')
    cooking_time = models.PositiveSmallIntegerField(
        'Время приготовления',
        validators=[MinValueValidator(MIN_COOKING_TIME,
                    message='Время приготовления блюда не менее одной минуты')]
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Рецепт'
        verbose_name_plural = 'Рецепты'
        default_related_name = 'recipes'

    def __str__(self):
        return f'Рецепт автора - {self.author.username}'


class IngredientRecipe(models.Model):
    ingredient = models.ForeignKey(Ingredient, on_delete=models.CASCADE)
    recipe = models.ForeignKey(Recipe, on_delete=models.CASCADE)
    amount = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(MIN_COOKING_TIME,
                    message='Количество может быть только положительным')]
    )

    class Meta:
        verbose_name = 'Связь ингредиента и рецепта'
        verbose_name_plural = 'Связи игредиента и рецепта'

    def __str__(self):
        return (f'Связь ингредиента - {self.ingredient.name} '
                f'и рецепта - {self.recipe.name}')


class Subscription(models.Model):
    subscriber = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='following',
        verbose_name='Подписчик'
    )
    author = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='followers',
        verbose_name='Автор'
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Подписка'
        verbose_name_plural = 'Подписки'
        indexes = [
            models.Index(fields=['subscriber', 'author']),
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


class UserFavoritesModel(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Избранный рецепт пользователя'
        verbose_name_plural = 'Избранные рецепты пользователя'
        default_related_name = 'favorites'
        unique_together = ('user', 'recipe')
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_user_favorite_recipe'
            )
        ]

    def __str__(self):
        return f'Избранные рецепты пользователя {self.user.username}'


class UserShoppingList(BaseUserRecipeModel):

    class Meta(BaseUserRecipeModel.Meta):
        verbose_name = 'Список покупок'
        default_related_name = 'shopping_list'
        unique_together = ('user', 'recipe')
        constraints = [
            models.UniqueConstraint(
                fields=['user', 'recipe'],
                name='unique_user_shopping_recipe'
            )
        ]

    def __str__(self):
        return f'Список покупок пользователя {self.user.username}'
