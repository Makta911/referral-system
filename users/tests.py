from django.test import TestCase, Client, override_settings
from django.urls import reverse
from django.contrib.auth import get_user_model
from rest_framework import status
import json
from unittest.mock import patch
from .models import SMSVerification

User = get_user_model()


# Декоратор для отключения реальной отправки SMS в тестах
@override_settings(USE_REAL_SMS=False)
class UserModelTests(TestCase):
    """Тесты модели пользователя"""

    def test_create_user(self):
        """Тест создания пользователя"""
        user = User.objects.create_user(
            phone_number='+79991234567',
            password='testpass123'
        )
        self.assertEqual(user.phone_number, '+79991234567')
        self.assertTrue(user.invite_code)
        self.assertEqual(len(user.invite_code), 6)

    def test_generate_invite_code(self):
        """Тест генерации инвайт-кода"""
        user1 = User.objects.create_user(phone_number='+79991234567')
        user2 = User.objects.create_user(phone_number='+79997654321')

        self.assertNotEqual(user1.invite_code, user2.invite_code)
        self.assertEqual(len(user1.invite_code), 6)
        self.assertEqual(len(user2.invite_code), 6)

    def test_invite_code_unique(self):
        """Тест уникальности инвайт-кода"""
        user1 = User.objects.create_user(phone_number='+79991234567')
        user2 = User.objects.create_user(phone_number='+79997654321')

        self.assertNotEqual(user1.invite_code, user2.invite_code)

    def test_get_referred_users(self):
        """Тест получения приглашенных пользователей"""
        user1 = User.objects.create_user(phone_number='+79991234567')
        user2 = User.objects.create_user(
            phone_number='+79997654321',
            activated_invite_code=user1.invite_code
        )
        user3 = User.objects.create_user(
            phone_number='+79991112233',
            activated_invite_code=user1.invite_code
        )

        referred = user1.get_referred_users()
        self.assertEqual(referred.count(), 2)
        self.assertIn(user2, referred)
        self.assertIn(user3, referred)


@override_settings(USE_REAL_SMS=False)
class SMSVerificationModelTests(TestCase):
    """Тесты модели SMS подтверждения"""

    def test_generate_code(self):
        """Тест генерации кода"""
        code = SMSVerification.generate_code()
        self.assertEqual(len(code), 4)
        self.assertTrue(code.isdigit())

    def test_create_verification(self):
        """Тест создания подтверждения"""
        sms = SMSVerification.objects.create(
            phone_number='+79991234567',
            code='1234'
        )
        self.assertEqual(sms.phone_number, '+79991234567')
        self.assertEqual(sms.code, '1234')
        self.assertFalse(sms.is_verified)
        self.assertIsNotNone(sms.created_at)

    def test_is_expired(self):
        """Тест проверки истечения срока"""
        sms = SMSVerification.objects.create(
            phone_number='+79991234567',
            code='1234'
        )
        self.assertFalse(sms.is_expired(expire_minutes=5))
        self.assertTrue(hasattr(sms, 'is_expired'))


@override_settings(USE_REAL_SMS=False)
class APITests(TestCase):
    """Тесты API"""

    def setUp(self):
        self.client = Client()
        self.phone = '+79991234567'
        self.phone2 = '+79997654321'

    def test_request_code(self):
        """Тест запроса кода"""
        response = self.client.post(
            reverse('request_code'),
            data=json.dumps({'phone_number': self.phone}),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['phone_number'], self.phone)

        self.assertTrue(
            SMSVerification.objects.filter(phone_number=self.phone).exists()
        )

    def test_request_code_invalid_phone(self):
        """Тест запроса с неверным номером"""
        response = self.client.post(
            reverse('request_code'),
            data=json.dumps({'phone_number': '123'}),
            content_type='application/json'
        )
        # Должно быть 400, но сейчас 200 - нужно исправить валидацию
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_verify_code(self):
        """Тест подтверждения кода"""
        self.client.post(
            reverse('request_code'),
            data=json.dumps({'phone_number': self.phone}),
            content_type='application/json'
        )

        verification = SMSVerification.objects.filter(
            phone_number=self.phone
        ).latest('created_at')

        response = self.client.post(
            reverse('verify_code'),
            data=json.dumps({
                'phone_number': self.phone,
                'code': verification.code
            }),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn('user', response.json())

        self.assertTrue(
            User.objects.filter(phone_number=self.phone).exists()
        )

    def test_verify_invalid_code(self):
        """Тест неверного кода"""
        # Сначала запрашиваем код
        self.client.post(
            reverse('request_code'),
            data=json.dumps({'phone_number': self.phone}),
            content_type='application/json'
        )

        response = self.client.post(
            reverse('verify_code'),
            data=json.dumps({
                'phone_number': self.phone,
                'code': '0000'
            }),
            content_type='application/json'
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_profile_access(self):
        """Тест доступа к профилю"""
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.json()['phone_number'], self.phone)

    def test_profile_unauthorized(self):
        """Тест доступа к профилю без авторизации"""
        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, status.HTTP_403_FORBIDDEN)

    def test_activate_invite(self):
        """Тест активации инвайт-кода"""
        user1 = User.objects.create_user(phone_number=self.phone)
        user2 = User.objects.create_user(phone_number=self.phone2)

        self.client.force_login(user2)

        response = self.client.post(
            reverse('activate_invite'),
            data=json.dumps({'invite_code': user1.invite_code}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        user2.refresh_from_db()
        self.assertEqual(user2.activated_invite_code, user1.invite_code)

    def test_cannot_activate_own_code(self):
        """Тест запрета активации своего кода"""
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.post(
            reverse('activate_invite'),
            data=json.dumps({'invite_code': user.invite_code}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())

    def test_cannot_activate_twice(self):
        """Тест запрета повторной активации"""
        user1 = User.objects.create_user(phone_number=self.phone)
        # Используем 6-символьный код
        user2 = User.objects.create_user(
            phone_number=self.phone2,
            activated_invite_code='ABC123'  # ровно 6 символов
        )

        self.client.force_login(user2)

        response = self.client.post(
            reverse('activate_invite'),
            data=json.dumps({'invite_code': user1.invite_code}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('error', response.json())

    def test_activate_nonexistent_code(self):
        """Тест активации несуществующего кода"""
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.post(
            reverse('activate_invite'),
            data=json.dumps({'invite_code': 'NONE123'}),
            content_type='application/json'
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_referred_users_list(self):
        """Тест списка приглашенных пользователей"""
        user1 = User.objects.create_user(phone_number=self.phone)
        user2 = User.objects.create_user(
            phone_number=self.phone2,
            activated_invite_code=user1.invite_code
        )

        self.client.force_login(user1)
        response = self.client.get(reverse('profile'))

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertIn(self.phone2, response.json()['referred_users'])

    def test_logout(self):
        """Тест выхода из системы"""
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.post(reverse('api_logout'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)


@override_settings(USE_REAL_SMS=False)
class TemplateTests(TestCase):
    """Тесты шаблонов"""

    def setUp(self):
        self.client = Client()

    def test_login_page(self):
        """Тест страницы входа"""
        response = self.client.get(reverse('login_page'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'users/login.html')

    def test_verify_page_without_phone(self):
        """Тест страницы подтверждения без номера"""
        response = self.client.get(reverse('verify_page'))
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

    def test_verify_page_with_phone(self):
        """Тест страницы подтверждения с номером"""
        response = self.client.get(reverse('verify_page') + '?phone=%2B79991234567')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'users/verify.html')

    def test_profile_page_unauthorized(self):
        """Тест страницы профиля без авторизации"""
        response = self.client.get(reverse('profile_page'))
        self.assertEqual(response.status_code, status.HTTP_302_FOUND)

    def test_profile_page_authorized(self):
        """Тест страницы профиля с авторизацией"""
        user = User.objects.create_user(phone_number='+79991234567')
        self.client.force_login(user)

        response = self.client.get(reverse('profile_page'))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertTemplateUsed(response, 'users/profile.html')