import random
import string
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone
from datetime import timedelta


def generate_invite_code():
    """Генерирует 6-значный код из букв и цифр"""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=6))


class User(AbstractUser):
    """Расширенная модель пользователя"""
    username = None  # Убираем username
    phone_number = models.CharField(max_length=15, unique=True, verbose_name='Номер телефона')
    invite_code = models.CharField(
        max_length=6,
        unique=True,
        default=generate_invite_code,
        verbose_name='Инвайт-код пользователя'
    )
    activated_invite_code = models.CharField(
        max_length=6,
        blank=True,
        null=True,
        verbose_name='Активированный инвайт-код'
    )

    # Добавляем related_name для групп и разрешений
    groups = models.ManyToManyField(
        'auth.Group',
        verbose_name='groups',
        blank=True,
        help_text='The groups this user belongs to.',
        related_name='custom_user_set',
        related_query_name='custom_user',
    )
    user_permissions = models.ManyToManyField(
        'auth.Permission',
        verbose_name='user permissions',
        blank=True,
        help_text='Specific permissions for this user.',
        related_name='custom_user_set',
        related_query_name='custom_user',
    )

    USERNAME_FIELD = 'phone_number'
    REQUIRED_FIELDS = []  # Не требуем email и username

    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'

    def __str__(self):
        return self.phone_number

    def get_referred_users(self):
        """Возвращает пользователей, которые активировали инвайт-код текущего пользователя"""
        return User.objects.filter(activated_invite_code=self.invite_code)


class SMSVerification(models.Model):
    """Модель для хранения кодов подтверждения"""
    phone_number = models.CharField(max_length=15, db_index=True)
    code = models.CharField(max_length=4)
    created_at = models.DateTimeField(auto_now_add=True)
    is_verified = models.BooleanField(default=False)

    class Meta:
        verbose_name = 'SMS подтверждение'
        verbose_name_plural = 'SMS подтверждения'

    def is_expired(self, expire_minutes=5):
        """Проверяет, истек ли срок действия кода"""
        expire_time = self.created_at + timedelta(minutes=expire_minutes)
        return timezone.now() > expire_time

    @staticmethod
    def generate_code():
        """Генерирует 4-значный код"""
        return f"{random.randint(0, 9999):04d}"