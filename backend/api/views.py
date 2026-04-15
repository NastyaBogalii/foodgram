from django.contrib.auth import get_user_model
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django_filters.rest_framework import DjangoFilterBackend
from djoser.views import UserViewSet
from recipes.filters import IngredientSearchFilter, RecipeFilter
from recipes.models import (Ingredient, Recipe, Subscription, Tag,
                            UserFavoritesModel, UserShoppingList)
from recipes.permissions import IsAuthorOrReadOnly
from recipes.serializers import (FoodgramUserSerializer, IngredientSerializer,
                                 RecipeCreateUpdateSerializer,
                                 RecipeReadSerializer, RecipeShortSerializer,
                                 TagSerializer, UserFollowSerializer)
from recipes.shopping_cart_renderer import render_shopping_cart
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

User = get_user_model()


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Tag.objects.all()
    serializer_class = TagSerializer
    lookup_field = 'id'
    permission_classes = [AllowAny]
    queryset = Tag.objects.all()


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter
    ]
    filterset_class = IngredientSearchFilter
    ordering_fields = ['name']
    ordering = ['name']
    permission_classes = [AllowAny]


class FoodgramUserViewSet(UserViewSet):
    queryset = User.objects.all()
    serializer_class = FoodgramUserSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]

    @action(['get'], detail=False, permission_classes=[IsAuthenticated])
    def me(self, request, *args, **kwargs):
        return super().me(request, *args, **kwargs)

    @action(
        detail=False,
        methods=['put', 'delete'],
        url_path='me/avatar',
        permission_classes=[IsAuthenticated]
    )
    def avatar(self, request):
        user = request.user
        if request.method == 'DELETE':
            if user.avatar:
                user.avatar.delete(save=False)
            user.avatar = None
            user.save(update_fields=['avatar'])
            return Response(status=status.HTTP_204_NO_CONTENT)

        avatar = request.FILES.get('avatar')
        if not avatar:
            raise ValidationError({'avatar': ['Это поле обязательно.']})

        serializer = FoodgramUserSerializer(
            instance=user,
            data={'avatar': avatar},
            partial=True,
            context={'request': request})
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(
            {'avatar': user.avatar.url})

    @action(
        detail=True, methods=['post', 'delete'],
        url_path='subscribe', permission_classes=[IsAuthenticated])
    def subscribe(self, request, pk):
        user = request.user

        if user.id == pk:
            if request.method == 'POST':
                raise ValidationError('Нельзя подписаться на самого себя')
            return Response(status=status.HTTP_204_NO_CONTENT)

        if request.method == 'DELETE':
            get_object_or_404(
                Subscription, subscriber=user, author_id=pk).delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        subscription, created = Subscription.objects.get_or_create(
            subscriber=user, author_id=pk)

        if not created:
            raise ValidationError(
                f'Вы уже подписаны на пользователя '
                f'{subscription.author.username}')

        return Response(
            UserFollowSerializer(
                subscription.author,
                context={'request': request}).data,
            status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'],
            permission_classes=[IsAuthenticated])
    def subscriptions(self, request):
        return Response(self.get_paginated_response(
            UserFollowSerializer(
                self.paginate_queryset(
                    User.objects.filter(
                        followers__subscriber=request.user
                    ).select_related('avatar')),
                many=True,
                context={'request': request}).data).data)


class RecipeViewSet(ModelViewSet):
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter
    ]
    filterset_class = RecipeFilter
    permission_classes = (
        IsAuthenticatedOrReadOnly,
        IsAuthorOrReadOnly
    )
    queryset = Recipe.objects.all()

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return RecipeCreateUpdateSerializer
        return RecipeReadSerializer

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({'request': self.request})
        return context

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_link(self, request, pk=None):
        if Recipe.objects.filter(pk=pk).exists():
            return Response(
                {'short-link': request.build_absolute_uri(
                    reverse('short-link-redirect', args=[pk]))})

    def modify_collection(self, model, recipe_id, request):
        user = request.user
        if request.method == 'DELETE':
            get_object_or_404(
                model,
                user=user,
                recipe_id=recipe_id).delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        recipe = get_object_or_404(Recipe, pk=recipe_id)
        obj, created = model.objects.get_or_create(user=user, recipe=recipe)
        if not created:
            collection_name = self._get_collection_name(model)
            raise ValidationError(
                f'Рецепт "{recipe.name}" уже добавлен в {collection_name}')

        return Response(
            RecipeShortSerializer(recipe, context={'request': request}).data,
            status=status.HTTP_201_CREATED)

    def _get_collection_name(self, model):
        model_name = model.__name__.lower()
        collection_mapping = {
            'userfavorites': 'избранное',
            'usershoppinglist': 'список покупок',
            'subscription': 'подписки'}
        return collection_mapping.get(model_name, 'коллекцию')

    @action(
        detail=True,
        methods=['post', 'delete'],
        url_path='favorite',
        permission_classes=[IsAuthenticated]
    )
    def favorite(self, request, pk=None):
        return self.modify_collection(
            model=UserFavoritesModel,
            recipe_id=pk,
            request=request)

    @action(
        detail=True,
        methods=['post', 'delete'],
        url_path='shopping_cart',
        permission_classes=[IsAuthenticated])
    def shopping_cart(self, request, pk=None):
        return self.modify_collection(
            model=UserShoppingList,
            recipe_id=pk,
            request=request)


@action(detail=False, methods=['get'], url_path='download_shopping_cart',
        permission_classes=[IsAuthenticated])
def download_shopping_cart(self, request):
    user = request.user

    recipe_ids = UserShoppingList.objects.filter(
        user=user).values_list('recipe_id', flat=True)

    recipes = Recipe.objects.filter(id__in=recipe_ids).prefetch_related(
        'ingredients_through__ingredient'
    )

    ingredient_dict = {}
    for recipe in recipes:
        for ingredient_recipe in recipe.ingredients_through.all():
            ingredient = ingredient_recipe.ingredient
            amount = ingredient_recipe.amount

            if ingredient.name in ingredient_dict:
                ingredient_dict[ingredient.name]['amount'] += amount
            else:
                ingredient_dict[ingredient.name] = {
                    'unit': ingredient.measurement_unit,
                    'amount': amount}

    content = render_shopping_cart(ingredient_dict, recipes)

    return FileResponse(
        content.encode('utf-8'),
        filename='shopping_cart_list.txt',
        as_attachment=True,
        content_type='text/plain'
    )
