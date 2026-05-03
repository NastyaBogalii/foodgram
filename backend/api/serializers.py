from collections import Counter

from djoser.serializers import UserSerializer
from drf_extra_fields.fields import Base64ImageField
from recipes.constants import MIN_COOKING_TIME, MIN_INGREDIENT_AMOUNT
from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingList, Subscription, Tag, User)
from rest_framework import serializers


class FoodgramUserSerializer(UserSerializer):
    is_subscribed = serializers.SerializerMethodField(read_only=True)

    class Meta:
        model = User
        fields = (*UserSerializer.Meta.fields, 'is_subscribed', 'avatar')
        read_only_fields = fields

    def get_is_subscribed(self, user_instance):
        request = self.context.get('request')
        return (
            request
            and not request.user.is_anonymous
            and user_instance != request.user
            and Subscription.objects.filter(
                subscriber=request.user,
                author=user_instance).exists())


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ('id', 'name', 'slug')


class IngredientSerializer(serializers.ModelSerializer):
    class Meta:
        model = Ingredient
        fields = ('id', 'name', 'measurement_unit')


class RecipeIngredientReadSerializer(serializers.ModelSerializer):
    id = serializers.IntegerField(source='ingredient.id')
    name = serializers.CharField(source='ingredient.name', read_only=True)
    measurement_unit = serializers.CharField(
        source='ingredient.measurement_unit',
        read_only=True
    )

    class Meta:
        model = RecipeIngredient
        fields = ('id', 'name', 'measurement_unit', 'amount')
        read_only_fields = fields


class RecipeIngredientWriteSerializer(serializers.Serializer):
    id = serializers.PrimaryKeyRelatedField(queryset=Ingredient.objects.all())
    amount = serializers.IntegerField(min_value=MIN_INGREDIENT_AMOUNT)


class RecipeReadSerializer(serializers.ModelSerializer):
    tags = TagSerializer(many=True, read_only=True)
    author = FoodgramUserSerializer(read_only=True)
    ingredients = RecipeIngredientReadSerializer(
        many=True,
        source='ingredient_recipes',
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
        return (request and not request.user.is_anonymous
                and model.objects.filter(
                    user=request.user, recipe=recipe).exists())

    def get_is_favorited(self, recipe):
        return self._is_recipe_in_user_collection(recipe, Favorite)

    def get_is_in_shopping_cart(self, recipe):
        return self._is_recipe_in_user_collection(recipe, ShoppingList)


class RecipeCreateUpdateSerializer(serializers.ModelSerializer):
    ingredients = RecipeIngredientWriteSerializer(
        many=True,
        required=True,
        label='Продукты'
    )
    tags = serializers.PrimaryKeyRelatedField(
        many=True,
        queryset=Tag.objects.all(),
        label='Теги'
    )
    image = Base64ImageField(required=True)
    cooking_time = serializers.IntegerField(
        required=True, min_value=MIN_COOKING_TIME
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
                f'Список {item_type} не может быть пустым.'
            )

        item_ids = [id_getter(item) for item in items]
        duplicates = [
            item_id for item_id, count in Counter(item_ids).items()
            if count > 1
        ]

        if duplicates:
            raise serializers.ValidationError(
                f'Id дублирующихся {item_type} в списке: {duplicates}.'
            )
        return items

    def validate_ingredients(self, ingredients):
        return self._validate_unique_items(
            ingredients,
            'ингредиентов',
            lambda item: item['id'
                              ].id if isinstance(item['id'],
                                                 Ingredient) else item['id']
        )

    def validate_tags(self, tags):
        return self._validate_unique_items(
            tags,
            'тегов',
            lambda tag: tag.id
        )

    def _set_tags_and_ingredients(self, instance, tags, ingredients):
        if tags is not None:
            instance.tags.set(tags)
        if ingredients is not None:
            instance.ingredient_recipes.all().delete()
            ingredient_objects = []
            for item in ingredients:
                ingredient_objects.append(
                    RecipeIngredient(
                        recipe=instance,
                        ingredient=item['id'],
                        amount=item['amount']
                    )
                )
            RecipeIngredient.objects.bulk_create(ingredient_objects)

    def create(self, validated_data):
        tags = validated_data.pop('tags')
        ingredients = validated_data.pop('ingredients')
        recipe = Recipe.objects.create(**validated_data)
        self._set_tags_and_ingredients(recipe, tags, ingredients)
        return recipe

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        ingredients = validated_data.pop('ingredients', None)
        for attr, value in validated_data.items():
            setattr(instance, attr, value)
        instance.save()
        self._set_tags_and_ingredients(instance, tags, ingredients)
        return instance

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
        limit = int(self.context.get('request').GET.get('limit', 10**10))
        return RecipeShortSerializer(
            user.recipes.all()[:limit],
            many=True,
            context=self.context
        ).data
