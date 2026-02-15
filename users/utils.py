import requests
import logging
import time
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)


def send_sms_via_smsaero(phone, code):
    """Отправка SMS через SMS Aero"""
    if not settings.SMS_API_KEY:
        logger.warning("SMS API key not configured, using simulation")
        return simulate_sms_delay(phone, code)

    try:
        response = requests.post(
            settings.SMS_API_URL,
            auth=(settings.SMS_API_KEY, ''),
            json={
                'number': phone,
                'text': f'Ваш код подтверждения: {code}',
                'sign': settings.SMS_SENDER
            },
            timeout=10
        )
        response.raise_for_status()
        logger.info(f"SMS sent to {phone} with code {code}")
        return True
    except Exception as e:
        logger.error(f"Failed to send SMS: {e}")
        return simulate_sms_delay(phone, code)


def simulate_sms_delay(phone, code):
    """Имитирует отправку SMS с задержкой"""
    logger.info(f"SIMULATION: SMS to {phone} with code {code}")
    time.sleep(2)  # Задержка 2 секунды
    return True


def send_verification_code(phone, code):
    """Отправляет код подтверждения"""
    if settings.USE_REAL_SMS and settings.SMS_API_KEY:
        return send_sms_via_smsaero(phone, code)
    else:
        return simulate_sms_delay(phone, code)