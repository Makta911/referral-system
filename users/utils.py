import requests
import logging
import time
from urllib.parse import quote
from django.conf import settings

logger = logging.getLogger(__name__)


def send_sms_via_smsaero(phone, code):
    """Отправка SMS через SMS Aero"""
    if not settings.SMS_API_KEY:
        logger.warning("SMS API key not configured, using simulation")
        return simulate_sms_delay(phone, code)

    try:
        # Очищаем номер от +, пробелов, дефисов
        clean_phone = phone.replace('+', '').replace(' ', '').replace('-', '')

        # Формируем URL с параметрами запроса
        base_url = "https://gate.smsaero.ru/v2/sms/send"

        # Кодируем текст для URL
        text = f'Ваш код подтверждения: {code}'
        encoded_text = quote(text)

        # Формируем полный URL с параметрами
        url = f"{base_url}?number={clean_phone}&text={encoded_text}&sign={settings.SMS_SENDER}"

        # Детальное логирование
        logger.info("=" * 50)
        logger.info("SMS Aero Request Details:")
        logger.info(f"Phone (original): {phone}")
        logger.info(f"Phone (clean): {clean_phone}")
        logger.info(f"Code: {code}")
        logger.info(f"Text: {text}")
        logger.info(f"Sign: {settings.SMS_SENDER}")
        logger.info(f"Email: {settings.SMSAERO_EMAIL}")
        logger.info(f"API Key: {settings.SMS_API_KEY[:5]}...{settings.SMS_API_KEY[-5:]}")
        logger.info(f"Full URL: {base_url}?number={clean_phone}&text={encoded_text}&sign={settings.SMS_SENDER}")
        logger.info("=" * 50)

        # Используем Basic Auth с email и API ключом
        response = requests.get(
            url,
            auth=(settings.SMSAERO_EMAIL, settings.SMS_API_KEY),
            headers={'accept': 'application/json'},
            timeout=10
        )

        logger.info(f"Response status: {response.status_code}")
        logger.info(f"Response headers: {dict(response.headers)}")
        logger.info(f"Response body: {response.text}")

        if response.status_code == 200:
            result = response.json()
            if result.get('success'):
                logger.info(f"✅ SMS sent successfully! ID: {result['data'][0]['id']}")
                return True
            else:
                logger.error(f"❌ SMS Aero error: {result.get('message')}")
                return simulate_sms_delay(phone, code)
        else:
            logger.error(f"❌ Failed to send SMS. Status: {response.status_code}")
            logger.error(f"Response: {response.text}")
            return simulate_sms_delay(phone, code)

    except requests.exceptions.RequestException as e:
        logger.error(f"❌ Request exception: {e}")
        if hasattr(e, 'response') and e.response:
            logger.error(f"Response content: {e.response.text}")
        return simulate_sms_delay(phone, code)
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        return simulate_sms_delay(phone, code)


def simulate_sms_delay(phone, code):
    """Имитирует отправку SMS с задержкой"""
    print(f"🔐 SIMULATION: SMS to {phone} with code {code}")
    logger.info(f"🔐 SIMULATION: SMS to {phone} with code {code}")
    time.sleep(2)
    return True


def send_verification_code(phone, code):
    """Отправляет код подтверждения"""
    if settings.USE_REAL_SMS and hasattr(settings, 'SMSAERO_EMAIL') and settings.SMS_API_KEY:
        logger.info(f"📱 Using REAL SMS for {phone}")
        return send_sms_via_smsaero(phone, code)
    else:
        logger.info(f"🎭 Using SIMULATION for {phone}")
        return simulate_sms_delay(phone, code)