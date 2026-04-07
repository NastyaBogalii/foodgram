from api.constants import MIN_COOKING_TIME, MIN_INGREDIENT_AMOUNT
from api.models import (Ingredient, IngredientRecipe, Recipe, Subscription,
                        Tag, User, UserFavoritesModel, UserShoppingList)
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from djoser.serializers import UserSerializer
from drf_extra_fields.fields import Base64ImageField
from rest_framework import serializers
from rest_framework.authtoken.models import Token


class FoodgramUserSerializer(UserSerializer):
    is_subscribed = serializers.SerializerMethodField()
    avatar = Base64ImageField(required=False, allow_null=True)

    class Meta:
        model = User
        fields = (
            'id', 'email', 'username', 'first_name',
            'last_name', 'avatar', 'is_subscribed'
        )

    def get_is_subscribed(self, user_instance):
        request = self.context.get('request')
        if not request or not request.user.is_authenticated:
            return False
        if hasattr(user_instance, 'is_subscribed_to_current_user'):
            return user_instance.is_subscribed_to_current_user
        return Subscription.objects.filter(
            subscriber=request.user,
            author=user_instance
        ).exists()


class TokenCreateSerializer(serializers.Serializer):
    email = serializers.EmailField()
    password = serializers.CharField()

    def validate(self, attrs):
        email = attrs.get('email')
        password = attrs.get('password')

        user = User.objects.filter(email=email).first()
        if user and user.check_password(password):
            token, created = Token.objects.get_or_create(user=user)
            attrs['user'] = user
            attrs['auth_token'] = token.key
            return attrs
        raise serializers.ValidationError('Неверные учётные данные')


class TokenGetResponseSerializer(serializers.ModelSerializer):
    auth_token = serializers.CharField(source='key')

    class Meta:
        model = Token
        fields = ['auth_token']


class SetPasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField()
    new_password = serializers.CharField()
    re_new_password = serializers.CharField()

    def validate(self, data):
        if data['new_password'] != data['re_new_password']:
            raise serializers.ValidationError(
                {'re_new_password': 'Пароли не совпадают'})

        try:
            validate_password(data['new_password'])
        except ValidationError as e:
            raise serializers.ValidationError({'new_password': e.messages})

        return data

    def save(self, **kwargs):
        user = self.context['request'].user
        current_password = self.validated_data['current_password']

        if not user.check_password(current_password):
            raise serializers.ValidationError(
                {'current_password': 'Неверный текущий пароль'})

        user.set_password(self.validated_data['new_password'])
        user.save()
        return user


class UserRegistrationSerializer(serializers.ModelSerializer):
    first_name = serializers.CharField(required=True)
    last_name = serializers.CharField(required=True)

    class Meta:
        model = User
        fields = (
            'id', 'email', 'username', 'first_name',
            'last_name', 'password'
        )
        extra_kwargs = {'password': {'write_only': True}}

    def create(self, validated_data):
        first_name = validated_data.pop('first_name')
        last_name = validated_data.pop('last_name')

        user = User.objects.create_user(**validated_data)
        user.first_name = first_name
        user.last_name = last_name
        user.save()

        return user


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
    amount = serializers.IntegerField(
        min_value=MIN_INGREDIENT_AMOUNT,
        help_text="Количество ингредиента (должно быть положительным)"
    )

    class Meta:
        model = IngredientRecipe
        fields = ('id', 'name', 'measurement_unit', 'amount')
        read_only_fields = ('name', 'measurement_unit')


class IngredientRecipeWriteSerializer(serializers.ModelSerializer):
    id = serializers.PrimaryKeyRelatedField(
        queryset=Ingredient.objects.all(),
        source='ingredient',
        help_text="ID ингредиента из справочника"
    )
    amount = serializers.IntegerField(
        min_value=MIN_INGREDIENT_AMOUNT,
        error_messages={
            'min_value': (
                f'Количество должно быть не менее {MIN_INGREDIENT_AMOUNT}.')
        },
        help_text="Количество ингредиента в указанных единицах измерения"
    )

    class Meta:
        model = IngredientRecipe
        fields = ('id', 'amount')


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

    def get_is_favorited(self, recipe):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return UserFavoritesModel.objects.filter(
            user=request.user, recipe=recipe
        ).exists()

    def get_is_in_shopping_cart(self, recipe):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return UserShoppingList.objects.filter(
            user=request.user, recipe=recipe
        ).exists()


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

    def validate_ingredients(self, ingredients):
        if not ingredients:
            raise serializers.ValidationError(
                'Список ингредиентов не может быть пустым.')

        ingredient_ids = [item['ingredient'].id for item in ingredients]
        if len(ingredient_ids) != len(set(ingredient_ids)):
            raise serializers.ValidationError(
                'Дублируются ингредиенты в списке.')
        return ingredients

    def validate_tags(self, tags):
        if not tags:
            raise serializers.ValidationError(
                'Список тегов не может быть пустым.')
        tag_ids = [tag.id for tag in tags]
        if len(tag_ids) != len(set(tag_ids)):
            raise serializers.ValidationError('Дублируются теги в списке.')
        return tags

    def _set_tags_and_ingredients(self, instance, tags, ingredients):
        instance.tags.set(tags)
        instance.ingredientrecipe_set.all().delete()
        IngredientRecipe.objects.bulk_create([
            IngredientRecipe(
                recipe=instance,
                ingredient=item['ingredient'],
                amount=item['amount']
            ) for item in ingredients
        ])

    def create(self, validated_data):
        tags = validated_data.pop('tags')
        ingredients = validated_data.pop('ingredients')
        recipe = super().create(validated_data)
        self._set_tags_and_ingredients(recipe, tags, ingredients)
        return recipe

    def update(self, instance, validated_data):
        tags = validated_data.pop('tags', None)
        ingredients = validated_data.pop('ingredients', None)

        if tags is not None or ingredients is not None:
            if tags is None:
                tags = instance.tags.all()
            if ingredients is None:
                ingredients = list(instance.ingredientrecipe_set.all())
            self._set_tags_and_ingredients(instance, tags, ingredients)

        return super().update(instance, validated_data)

    def to_representation(self, instance):
        return RecipeReadSerializer(instance, context=self.context).data


class RecipeShortSerializer(serializers.ModelSerializer):
    class Meta:
        model = Recipe
        fields = ('id', 'name', 'image', 'cooking_time')


class CustomUserSerializer(UserSerializer):
    is_subscribed = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = (*UserSerializer.Meta.fields, 'avatar', 'is_subscribed')

    def get_is_subscribed(self, followed_user):
        request = self.context.get('request')
        if not request or request.user.is_anonymous:
            return False
        return Subscription.objects.filter(
            subscriber=request.user,
            author=followed_user
        ).exists()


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
        limit = self.context.get('limit_recipes', 3)
        recipes = user.recipes.only(
            'id', 'name', 'image', 'cooking_time'
        ).order_by('-created_at')[:limit]

        return RecipeShortSerializer(
            recipes,
            many=True,
            context=self.context
        ).data
