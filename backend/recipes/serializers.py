from djoser.serializers import UserSerializer
from drf_extra_fields.fields import Base64ImageField
from rest_framework import serializers

from backend.recipes.constants import MIN_COOKING_TIME, MIN_INGREDIENT_AMOUNT
from backend.recipes.models import (Ingredient, IngredientRecipe, Recipe,
                                    Subscription, Tag, User, UserFavorites,
                                    UserShoppingList)


class FoodgramUserSerializer(UserSerializer):
    is_subscribed = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = (
            'id', 'email', 'username', 'first_name',
            'last_name', 'avatar', 'is_subscribed'
        )
        read_only_fields = fields

    def get_is_subscribed(self, user_instance):
        request = self.context.get('request')
        return (
            request
            and not request.user.is_anonymous
            and user_instance != request.user
            and (
                hasattr(user_instance, 'is_subscribed_to_current_user')
                and user_instance.is_subscribed_to_current_user
                or Subscription.objects.filter(
                    subscriber=request.user, author=user_instance).exists()
            )
        )


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name', 'slug')


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ('id', 'name', 'measurement_unit')


class IngredientRecipeReadSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='ingredient.id')
    name = serializers.CharField(source='ingredient.name', read_only=True)
    measurement_unit = serializers.CharField(
        source='ingredient.measurement_unit',
        read_only=True
    )

    class Meta:
        model = IngredientRecipe
        fields = ('id', 'name', 'measurement_unit', 'amount')
        read_only_fields = fields


class IngredientRecipeWriteSerializer(serializers.Serializer):
    id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.all(),
        source='ingredient'
    )
    amount = serializers.IntegerField(
        min_value=MIN_INGREDIENT_AMOUNT,
        error_messages={
            'min_value':
            (f'Количество должно быть не менее {MIN_INGREDIENT_AMOUNT}.')})


class RecipeReadSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    author = FoodgramUserSerializer(read_only=True)
    ingredients = IngredientRecipeReadSerializer(
        many=True,
        source='ingredientrecipe_set',
        read_only=True
    )
    is_favorited = serializers.SerializerMethodField()
    is_in_shopping_cart = serializers.SerializerMethodField()

    class Meta:
        model = Recipe
        fields = (
            'id', 'tags', 'author', 'ingredients', 'is_favorited',
            'is_in_shopping_cart', 'name', 'image', 'text', 'cooking_time'
        )
        read_only_fields = fields

    def _is_recipe_in_user_collection(self, recipe, model):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return model.objects.filter(user=request.user, recipe=recipe).exists()

    def get_is_favorited(self, recipe):
        return self._is_recipe_in_user_collection(recipe, UserFavorites)

    def get_is_in_shopping_cart(self, recipe):
        return self._is_recipe_in_user_collection(recipe, UserShoppingList)


class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    ingredients = IngredientRecipeWriteSerializer(
        many=True,
        required=True,
        label='Продукты'
    )
    tags = serializers.PrimaryKeyRelatedField(
        queryset=Tag.objects.all(),
        many=True,
        required=True,
        label='Теги'
    )
    image = Base64ImageField(required=True)
    cooking_time = serializers.IntegerField(
        required=True,
        min_value=MIN_COOKING_TIME
    )

    class Meta:
        model = Recipe
        fields = [
            'ingredients', 'tags', 'image', 'name',
            'text', 'cooking_time'
        ]

    def _validate_unique_items(self, items, item_type, id_getter):
        if not items:
            raise serializers.ValidationError(
                f'Список {item_type} не может быть пустым.')

        item_ids = [id_getter(item) for item in items]
        seen = set()
        duplicates = set()

        for item_id in item_ids:
            if item_id in seen:
                duplicates.add(item_id)
            else:
                seen.add(item_id)

        if duplicates:
            sorted_duplicates = sorted(duplicates)
            raise serializers.ValidationError(
                (f'Id Дублирующихся {item_type} в списке: '
                 f'{", ".join(map(str, sorted_duplicates))}.'))
        return items

    def validate_ingredients(self, ingredients):
        return self._validate_unique_items(
            ingredients,
            'ингредиентов',
            lambda item: item['ingredient'].id)

    def validate_tags(self, tags):
        return self._validate_unique_items(
            tags,
            'тегов',
            lambda tag: tag.id)

    def _set_tags_and_ingredients(self, instance, tags, ingredients):
        instance.tags.set(tags)
        instance.ingredientrecipe_set.all().delete()
        IngredientRecipe.objects.bulk_create(
            IngredientRecipe(
                recipe=instance,
                ingredient=item['ingredient'],
                amount=item['amount']
            ) for item in ingredients
        )

    def create(self, validated_data):
        recipe = super().create(validated_data)
        self._set_tags_and_ingredients(
            recipe, validated_data.pop('tags'),
            validated_data.pop('ingredients'))
        return recipe

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', instance.tags.all())
        ingredients = validated_data.pop(
            'ingredients',
            list(instance.ingredientrecipe_set.all())
        )
        self._set_tags_and_ingredients(instance, tags, ingredients)
        return super().update(instance, validated_data)

    def to_representation(self, instance):
        return RecipeReadSerializer(instance, context=self.context).data


class RecipeShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recipe
        fields = ('id', 'name', 'image', 'cooking_time')
        read_only_fields = fields


class UserFollowSerializer(UserSerializer):
    recipes = serializers.SerializerMethodField()
    recipes_count = serializers.IntegerField(
        source='recipes.count',
        read_only=True
    )

    class Meta:
        model = User
        fields = (*UserSerializer.Meta.fields, 'recipes', 'recipes_count')

    def get_recipes(self, user):
        return RecipeShortSerializer(
            user.recipes.only(
                'id', 'name', 'image', 'cooking_time')[:int(self.context.get(
                    'request').query_params.get('limit', 3))],
            many=True,
            context=self.context
        ).data
