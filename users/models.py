import random
import string
from django.db import models
from django.contrib.auth.models import AbstractUser, BaseUserManager
from django.utils import timezone
from datetime import timedelta


class UserManager(BaseUserManager):
    """Менеджер для кастомной модели пользователя"""

    def create_user(self, phone_number, password=None, **extra_fields):
        """Создание обычного пользователя"""
        if not phone_number:
            raise ValueError('Номер телефона обязателен')

        user = self.model(phone_number=phone_number, **extra_fields)
        if password:
            user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, phone_number, password=None, **extra_fields):
        """Создание суперпользователя"""
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)

        return self.create_user(phone_number, password, **extra_fields)


def generate_invite_code():
    """Генерирует 6-значный код из букв и цифр"""
    chars = string.ascii_uppercase + string.digits
    return ''.join(random.choices(chars, k=6))


class User(AbstractUser):
    """Расширенная модель пользователя"""
    username = None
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

    objects = UserManager()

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
    REQUIRED_FIELDS = []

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