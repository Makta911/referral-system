from rest_framework import serializers
from .models import User, SMSVerification
from .utils import send_verification_code


class PhoneNumberSerializer(serializers.Serializer):
    """Сериализатор для ввода номера телефона"""
    phone_number = serializers.CharField(max_length=15)

    def validate_phone_number(self, value):
        # Убираем все пробелы, дефисы и скобки
        cleaned = value.replace(' ', '').replace('-', '').replace('(', '').replace(')', '')

        # Проверяем что после очистки остались только цифры и возможно +
        if not cleaned.replace('+', '').isdigit():
            raise serializers.ValidationError("Номер телефона должен содержать только цифры, +, - и пробелы")

        # Проверяем длину (минимальная длина номера)
        digits_only = cleaned.replace('+', '')
        if len(digits_only) < 10 or len(digits_only) > 15:
            raise serializers.ValidationError("Неверная длина номера телефона")

        return cleaned


class VerifyCodeSerializer(serializers.Serializer):
    """Сериализатор для подтверждения кода"""
    phone_number = serializers.CharField(max_length=15)
    code = serializers.CharField(max_length=4)

    def validate(self, data):
        phone_number = data['phone_number']
        code = data['code']

        try:
            verification = SMSVerification.objects.filter(
                phone_number=phone_number,
                is_verified=False
            ).latest('created_at')

            if verification.is_expired():
                raise serializers.ValidationError("Код подтверждения истек")

            if verification.code != code:
                raise serializers.ValidationError("Неверный код подтверждения")

            data['verification'] = verification
            return data

        except SMSVerification.DoesNotExist:
            raise serializers.ValidationError("Код подтверждения не найден")


class InviteCodeSerializer(serializers.Serializer):
    """Сериализатор для активации инвайт-кода"""
    invite_code = serializers.CharField(max_length=6)

    def validate_invite_code(self, value):
        if not User.objects.filter(invite_code=value).exists():
            raise serializers.ValidationError("Указанный инвайт-код не существует")
        return value


class UserProfileSerializer(serializers.ModelSerializer):
    """Сериализатор профиля пользователя"""
    referred_users = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ['id', 'phone_number', 'invite_code', 'activated_invite_code', 'referred_users']
        read_only_fields = ['id', 'phone_number', 'invite_code']

    def get_referred_users(self, obj):
        return [user.phone_number for user in obj.get_referred_users()]