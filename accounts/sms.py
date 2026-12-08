import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_login_otp(phone: str, code: str) -> bool:
    """ارسال کد تایید ورود از طریق وب‌سرویس ایران پیامک."""
    api_key = getattr(settings, "IRANPAYAMAK_API_KEY", None)
    if settings.DEBUG and not api_key:
        logger.info("DEV IRANPAYAMAK OTP -> phone=%s code=%s", phone, code)
        return True

    url = "https://api.iranpayamak.com/ws/v1/sms/pattern"
    headers = {
        "Api-Key": api_key,
        "Content-Type": "application/json",
    }
    attr_name = getattr(settings, "IRANPAYAMAK_OTP_ATTR", "var1")
    payload = {
        "code": settings.IRANPAYAMAK_PATTERN_CODE,
        "attributes": {
            attr_name: str(code),
        },
        "recipient": str(phone),
        "line_number": str(settings.IRANPAYAMAK_LINE_NUMBER),
        "number_format": "english",
    }

    try:
        response = requests.post(url, headers=headers, json=payload, timeout=10)
        if response.status_code == 200:
            try:
                data = response.json()
                # اگر API فیلد خطا برگرداند، اینجا می‌توانید بررسی کنید
                logger.info("IranPayamak response for %s: %s", phone, data)
            except ValueError:
                pass
            return True

        logger.warning(
            "IranPayamak SMS failed (%s) for %s: %s",
            response.status_code,
            phone,
            response.text,
        )
        return False
    except Exception:
        logger.exception("Error while sending OTP via IranPayamak to %s", phone)
        return False