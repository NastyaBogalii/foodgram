from datetime import datetime

from api.filters import IngredientSearchFilter, RecipeFilter
from api.permissions import IsAuthorOrReadOnly
from api.serializers import (FoodgramUserSerializer, IngredientSerializer,
                             RecipeCreateUpdateSerializer,
                             RecipeReadSerializer, RecipeShortSerializer,
                             TagSerializer, UserFollowSerializer)
from django.contrib.auth import get_user_model
from django.db.models import Sum
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from django.template import loader
from django_filters.rest_framework import DjangoFilterBackend
from djoser.views import UserViewSet
from recipes.models import (Favorite, Ingredient, Recipe, RecipeIngredient,
                            ShoppingList, Subscription, Tag)
from rest_framework import filters, status, viewsets
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import (AllowAny, IsAuthenticated,
                                        IsAuthenticatedOrReadOnly)
from rest_framework.response import Response
from rest_framework.viewsets import ModelViewSet

User = get_user_model()


class TagViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = TagSerializer
    lookup_field = 'id'
    permission_classes = [AllowAny]
    queryset = Tag.objects.all()
    pagination_class = None


class IngredientViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Ingredient.objects.all()
    serializer_class = IngredientSerializer
    filter_backends = [DjangoFilterBackend, filters.OrderingFilter]
    filterset_class = IngredientSearchFilter
    ordering_fields = ['name']
    ordering = ['name']
    permission_classes = [AllowAny]
    pagination_class = None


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
    def subscribe(self, request, id):
        user = request.user

        if request.method == 'DELETE':
            get_object_or_404(
                Subscription, subscriber=user, author_id=id).delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        author = get_object_or_404(User, id=id)
        if user.id == id:
            raise ValidationError('Нельзя подписаться на самого себя')

        _, created = Subscription.objects.get_or_create(
            subscriber=user, author_id=id)

        if not created:
            raise ValidationError(
                f'Вы уже подписаны на пользователя {author.username}')

        return Response(
            UserFollowSerializer(
                get_object_or_404(User, id=id),
                context={'request': request}).data,
            status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'],
            permission_classes=[IsAuthenticated])
    def subscriptions(self, request):
        return self.get_paginated_response(
            UserFollowSerializer(
                self.paginate_queryset(
                    User.objects.filter(
                        author_subscriptions__subscriber=request.user)),
                many=True,
                context={'request': request}).data)


class RecipeViewSet(ModelViewSet):
    filter_backends = [
        DjangoFilterBackend,
        filters.OrderingFilter,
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
        path = f'/recipes/{pk}/'
        short_link = request.build_absolute_uri(path)
        return Response({'short-link': short_link})

    def modify_collection(self, model, recipe_id, request):
        user = request.user

        if request.method == 'DELETE':
            get_object_or_404(model, user=user, recipe_id=recipe_id).delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        recipe = get_object_or_404(Recipe, pk=recipe_id)
        _, created = model.objects.get_or_create(user=user, recipe=recipe)

        if not created:
            collection_name = model._meta.verbose_name.lower()
            raise ValidationError(
                f'Рецепт "{recipe.name}" уже добавлен в {collection_name}')

        return Response(
            RecipeShortSerializer(recipe, context={'request': request}).data,
            status=status.HTTP_201_CREATED)

    @action(
        detail=True,
        methods=['post', 'delete'],
        url_path='favorite',
        permission_classes=[IsAuthenticated]
    )
    def favorite(self, request, pk=None):
        return self.modify_collection(
            model=Favorite,
            recipe_id=pk,
            request=request)

    @action(
        detail=True,
        methods=['post', 'delete'],
        url_path='shopping_cart',
        permission_classes=[IsAuthenticated])
    def shopping_cart(self, request, pk=None):
        return self.modify_collection(
            model=ShoppingList,
            recipe_id=pk,
            request=request)

    @action(
    detail=False, methods=['get'], url_path='download_shopping_cart',
    permission_classes=[IsAuthenticated])
    def download_shopping_cart(self, request):
        user = request.user
        recipe_ids = ShoppingList.objects.filter(user=user).values_list(
            'recipe_id', flat=True)
        if not recipe_ids:
            return FileResponse(
                content_type='text/plain',
                filename='shopping_cart_list.txt',
                as_attachment=True,
                content=f'Список покупок пуст.')
        
        ingredients = RecipeIngredient.objects.filter(
            recipe_id__in=recipe_ids
            ).values(
                'ingredient__name',
                'ingredient__measurement_unit'
                ).annotate(
                    amount=Sum('amount')
                    ).order_by('ingredient__name')

        recipes = Recipe.objects.filter(id__in=recipe_ids)

        return FileResponse(
            loader.render_to_string(
                'shopping_cart_template.txt',
                {
                    'date': datetime.now().strftime('%d.%m.%Y'),
                    'ingredients': ingredients,
                    'recipes': recipes
                }),
                filename='shopping_cart_list.txt',
                as_attachment=True,
                content_type='text/plain')
