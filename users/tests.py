from django.test import TestCase, Client
from django.urls import reverse
from django.contrib.auth import get_user_model
from .models import SMSVerification

User = get_user_model()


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


class APITests(TestCase):
    """Тесты API"""

    def setUp(self):
        self.client = Client()
        self.phone = '+79991234567'

    def test_request_code(self):
        """Тест запроса кода"""
        response = self.client.post(
            reverse('request_code'),
            {'phone_number': self.phone},
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['phone_number'], self.phone)

        # Проверяем создание SMSVerification
        self.assertTrue(
            SMSVerification.objects.filter(phone_number=self.phone).exists()
        )

    def test_verify_code(self):
        """Тест подтверждения кода"""
        # Запрашиваем код
        self.client.post(
            reverse('request_code'),
            {'phone_number': self.phone},
            content_type='application/json'
        )

        # Получаем код из базы
        verification = SMSVerification.objects.filter(
            phone_number=self.phone
        ).latest('created_at')

        # Подтверждаем код
        response = self.client.post(
            reverse('verify_code'),
            {
                'phone_number': self.phone,
                'code': verification.code
            },
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)
        self.assertIn('user', response.json())

        # Проверяем создание пользователя
        self.assertTrue(
            User.objects.filter(phone_number=self.phone).exists()
        )

    def test_invalid_code(self):
        """Тест неверного кода"""
        response = self.client.post(
            reverse('verify_code'),
            {
                'phone_number': self.phone,
                'code': '0000'
            },
            content_type='application/json'
        )
        self.assertEqual(response.status_code, 400)

    def test_profile_access(self):
        """Тест доступа к профилю"""
        # Создаем пользователя и авторизуемся
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.get(reverse('profile'))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()['phone_number'], self.phone)

    def test_activate_invite(self):
        """Тест активации инвайт-кода"""
        # Создаем двух пользователей
        user1 = User.objects.create_user(phone_number='+79991234567')
        user2 = User.objects.create_user(phone_number='+79997654321')

        # Авторизуемся как user2
        self.client.force_login(user2)

        # Активируем код user1
        response = self.client.post(
            reverse('activate_invite'),
            {'invite_code': user1.invite_code},
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 200)

        # Проверяем обновление user2
        user2.refresh_from_db()
        self.assertEqual(user2.activated_invite_code, user1.invite_code)

    def test_cannot_activate_own_code(self):
        """Тест запрета активации своего кода"""
        user = User.objects.create_user(phone_number=self.phone)
        self.client.force_login(user)

        response = self.client.post(
            reverse('activate_invite'),
            {'invite_code': user.invite_code},
            content_type='application/json'
        )

        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())


class TemplateTests(TestCase):
    """Тесты шаблонов"""

    def setUp(self):
        self.client = Client()

    def test_login_page(self):
        """Тест страницы входа"""
        response = self.client.get(reverse('login_page'))
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, 'users/login.html')

    def test_verify_page_without_phone(self):
        """Тест страницы подтверждения без номера"""
        response = self.client.get(reverse('verify_page'))
        self.assertEqual(response.status_code, 302)  # Redirect to login

    def test_profile_page_unauthorized(self):
        """Тест страницы профиля без авторизации"""
        response = self.client.get(reverse('profile_page'))
        self.assertEqual(response.status_code, 302)  # Redirect to login