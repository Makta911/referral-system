import logging
from django.shortcuts import render, redirect
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_yasg.utils import swagger_auto_schema
from drf_yasg import openapi

from .models import User, SMSVerification
from .serializers import (
    PhoneNumberSerializer, VerifyCodeSerializer,
    InviteCodeSerializer, UserProfileSerializer
)
from .utils import send_verification_code

logger = logging.getLogger(__name__)


@swagger_auto_schema(
    method='post',
    request_body=PhoneNumberSerializer,
    responses={
        200: openapi.Response('Код отправлен'),
        400: 'Ошибка валидации'
    }
)
@api_view(['POST'])
@permission_classes([AllowAny])
def request_code(request):
    """Запрос кода подтверждения по номеру телефона"""
    serializer = PhoneNumberSerializer(data=request.data)
    if serializer.is_valid():
        phone_number = serializer.validated_data['phone_number']

        # Генерируем и сохраняем код
        code = SMSVerification.generate_code()
        SMSVerification.objects.create(
            phone_number=phone_number,
            code=code
        )

        # Отправляем код
        send_verification_code(phone_number, code)

        return Response({
            'message': 'Код подтверждения отправлен',
            'phone_number': phone_number
        })

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='post',
    request_body=VerifyCodeSerializer,
    responses={
        200: openapi.Response('Успешная авторизация'),
        400: 'Ошибка валидации'
    }
)
@api_view(['POST'])
@permission_classes([AllowAny])
def verify_code(request):
    """Подтверждение кода и авторизация"""
    serializer = VerifyCodeSerializer(data=request.data)
    if serializer.is_valid():
        phone_number = serializer.validated_data['phone_number']

        # Помечаем код как использованный
        verification = serializer.validated_data['verification']
        verification.is_verified = True
        verification.save()

        # Создаем или получаем пользователя
        user, created = User.objects.get_or_create(
            phone_number=phone_number,
            defaults={'username': phone_number}  # username для совместимости
        )

        # Авторизуем пользователя
        login(request, user, backend='django.contrib.auth.backends.ModelBackend')

        return Response({
            'message': 'Успешная авторизация',
            'user': UserProfileSerializer(user).data
        })

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@swagger_auto_schema(
    method='get',
    responses={200: UserProfileSerializer()}
)
@api_view(['GET'])
@permission_classes([IsAuthenticated])
def get_profile(request):
    """Получение профиля пользователя"""
    serializer = UserProfileSerializer(request.user)
    return Response(serializer.data)


@swagger_auto_schema(
    method='post',
    request_body=InviteCodeSerializer,
    responses={
        200: openapi.Response('Инвайт-код активирован'),
        400: 'Ошибка валидации'
    }
)
@api_view(['POST'])
@permission_classes([IsAuthenticated])
def activate_invite(request):
    """Активация инвайт-кода"""
    if request.user.activated_invite_code:
        return Response({
            'error': 'Вы уже активировали инвайт-код'
        }, status=status.HTTP_400_BAD_REQUEST)

    serializer = InviteCodeSerializer(data=request.data)
    if serializer.is_valid():
        invite_code = serializer.validated_data['invite_code']

        # Нельзя активировать свой собственный код
        if invite_code == request.user.invite_code:
            return Response({
                'error': 'Нельзя активировать свой собственный инвайт-код'
            }, status=status.HTTP_400_BAD_REQUEST)

        request.user.activated_invite_code = invite_code
        request.user.save()

        return Response({
            'message': 'Инвайт-код успешно активирован'
        })

    return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)


@api_view(['POST'])
@permission_classes([IsAuthenticated])
def logout_view(request):
    """Выход из системы"""
    logout(request)
    return Response({'message': 'Успешный выход'})


# Django Templates views
def login_page(request):
    """Страница ввода номера телефона"""
    return render(request, 'users/login.html')


def verify_page(request):
    """Страница подтверждения кода"""
    phone = request.GET.get('phone')
    if not phone:
        return redirect('login_page')
    return render(request, 'users/verify.html', {'phone': phone})


@login_required
def profile_page(request):
    """Страница профиля"""
    return render(request, 'users/profile.html', {'user': request.user})