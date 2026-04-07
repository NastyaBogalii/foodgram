from api.filters import IngredientSearchFilter, RecipeFilter
from api.models import (Ingredient, Recipe, Subscription, Tag,
                        UserFavoritesModel, UserShoppingList)
from api.permissions import IsAuthorOrReadOnly
from api.serializers import (FoodgramUserSerializer, IngredientSerializer,
                             RecipeCreateUpdateSerializer,
                             RecipeReadSerializer, RecipeShortSerializer,
                             TagSerializer, UserFollowSerializer)
from django.contrib.auth import get_user_model
from django.db.models import Prefetch
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.urls import reverse
from django_filters.rest_framework import DjangoFilterBackend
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

    def get_queryset(self):
        return Tag.objects.only('id', 'name', 'slug').order_by('name')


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

    def get_queryset(self):
        return Ingredient.objects.only(
            'id', 'name', 'measurement_unit'
        )


class FoodgramUserViewSet(ModelViewSet):
    def get_permissions(self):
        if self.action == 'list':
            return [AllowAny()]
        return [IsAuthenticated()]
    queryset = User.objects.only(
        'id', 'username', 'first_name', 'last_name', 'email', 'avatar'
    ).order_by('id').prefetch_related(
        Prefetch('recipes', queryset=Recipe.objects.only(
            'id', 'name', 'image', 'cooking_time').order_by('-created_at')))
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

        if request.method == 'PUT':
            avatar = request.FILES.get('avatar')
            if not avatar:
                raise ValidationError({'avatar': ['Это поле обязательно.']})

            serializer = FoodgramUserSerializer(
                instance=user,
                data={'avatar': avatar},
                partial=True,
                context={'request': request}
            )
            serializer.is_valid(raise_exception=True)
            serializer.save()

            return Response(
                {'avatar': user.avatar.url if user.avatar else None},
                status=status.HTTP_200_OK
            )

        if user.avatar:
            user.avatar.delete(save=False)
        user.avatar = None
        user.save(update_fields=['avatar'])
        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(detail=True, methods=['post', 'delete'],
            url_path='subscribe', permission_classes=[IsAuthenticated])
    def subscribe(self, request, **kwargs):
        author_id = kwargs['pk']
        user = request.user

        if user.id == author_id:
            raise ValidationError('Нельзя подписаться на самого себя')

        author = get_object_or_404(User, pk=author_id)

        subscription = Subscription.objects.filter(
            subscriber=user, author=author).first()

        if request.method == 'DELETE':
            if not subscription:
                return Response(
                    {'detail': 'Подписка не найдена'},
                    status=status.HTTP_404_NOT_FOUND)
            subscription.delete()
            return Response(status=status.HTTP_204_NO_CONTENT)

        if subscription:
            raise ValidationError(
                f'Вы уже подписаны на пользователя {author.username}')

        Subscription.objects.create(subscriber=user, author=author)
        serializer = UserFollowSerializer(author, context={'request': request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

    @action(detail=False, methods=['get'],
            permission_classes=[IsAuthenticated])
    def subscriptions(self, request):
        try:
            limit_recipes = int(request.query_params.get('recipes_limit', 20))
            limit_recipes = max(1, min(limit_recipes, 50))
            page_size = int(request.query_params.get('limit', 10))
            page_size = max(1, min(page_size, 100))
            self.pagination_class.page_size = page_size

        except (ValueError, TypeError):
            return Response(
                {'error': 'Некорректные параметры запроса'},
                status=status.HTTP_400_BAD_REQUEST
            )

        authors = User.objects.filter(
            follower__user=request.user
        ).select_related('avatar').order_by('-follower__created_at')

        paginated_qs = self.paginate_queryset(authors)

        serializer = UserFollowSerializer(
            paginated_qs,
            many=True,
            context={
                'request': request,
                'limit_recipes': limit_recipes
            }
        )
        response_data = self.get_paginated_response(serializer.data).data
        return Response(response_data)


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

    def get_serializer_class(self):
        if self.action in ('create', 'update', 'partial_update'):
            return RecipeCreateUpdateSerializer
        return RecipeReadSerializer

    def get_queryset(self):
        return Recipe.objects.select_related('author').prefetch_related(
            Prefetch(
                'tags',
                queryset=Tag.objects.only('id', 'name', 'color', 'slug')
            ),
            Prefetch(
                'ingredients__ingredient',
                queryset=Ingredient.objects.only('name', 'measurement_unit')
            )
        ).order_by('-created_at')

    def get_serializer_context(self):
        context = super().get_serializer_context()
        context.update({'request': self.request})
        return context

    def perform_create(self, serializer):
        serializer.save(author=self.request.user)

    @action(detail=True, methods=['get'], url_path='get-link')
    def get_link(self, request, pk=None):
        get_object_or_404(Recipe, pk=pk)
        short_link = request.build_absolute_uri(
            reverse('short-link-redirect', args=[pk])
        )
        return Response(
            {'short-link': short_link},
            status=status.HTTP_200_OK
        )

    def modify_collection(self, model, recipe_id, request, collection_name):
        user = request.user

        if request.method == 'DELETE':
            deleted, _ = model.objects.filter(
                user=user, recipe_id=recipe_id
            ).delete()
            if deleted == 0:
                return Response(
                    {'detail': f'Рецепт не найден в {collection_name}'},
                    status=status.HTTP_400_BAD_REQUEST
                )
            return Response(status=status.HTTP_204_NO_CONTENT)

        recipe = get_object_or_404(Recipe, pk=recipe_id)
        _, created = model.objects.get_or_create(user=user, recipe=recipe)
        if not created:
            raise ValidationError(f'Рецепт уже добавлен в {collection_name}')

        serializer = RecipeShortSerializer(recipe,
                                           context={'request': request})
        return Response(serializer.data, status=status.HTTP_201_CREATED)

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
            request=request,
            collection_name='избранное'
        )

    @action(
        detail=True,
        methods=['post', 'delete'],
        url_path='shopping_cart',
        permission_classes=[IsAuthenticated]
    )
    def shopping_cart(self, request, pk=None):
        return self.modify_collection(
            model=UserShoppingList,
            recipe_id=pk,
            request=request,
            collection_name='список покупок'
        )

    @action(detail=False, methods=['get'], url_path='download_shopping_cart',
            permission_classes=[IsAuthenticated])
    def download_shopping_cart(self, request):
        user = request.user

        recipe_ids = UserShoppingList.objects.filter(
            user=user).values_list('recipe_id', flat=True)

        if not recipe_ids:
            return Response(
                {'error': 'В списке покупок нет рецептов'},
                status=status.HTTP_404_NOT_FOUND)

        recipes = Recipe.objects.filter(id__in=recipe_ids).prefetch_related(
            'ingredientrecipe_set__ingredient')

        ingredient_dict = {}
        for recipe in recipes:
            for ingredient_recipe in recipe.ingredientrecipe_set.all():
                ingredient = ingredient_recipe.ingredient
                amount = ingredient_recipe.amount

                if ingredient.name in ingredient_dict:
                    ingredient_dict[ingredient.name]['amount'] += amount
                else:
                    ingredient_dict[ingredient.name] = {
                        'unit': ingredient.measurement_unit,
                        'amount': amount}

        if not ingredient_dict:
            return Response(
                {'error': 'В выбранных рецептах нет ингредиентов'},
                status=status.HTTP_404_NOT_FOUND)

        try:
            content = "Список покупок:\n\n"
            for name, data in ingredient_dict.items():
                content += f"{name} — {data['amount']} {data['unit']}\n"

            response = HttpResponse(content, content_type='text/plain')
            response['Content-Disposition'] = (
                'attachment; filename="shopping_cart_list.txt"')
            return response
        except Exception as e:
            return Response(
                {'error': f'Ошибка при формировании списка: {str(e)}'},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR)
