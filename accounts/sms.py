import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def send_login_otp(phone: str, code: str) -> bool:
    """ارسال کد تایید ورود از طریق وب‌سرویس پترن ایران پیامک."""
    api_key = getattr(settings, "IRANPAYAMAK_API_KEY", "")
    pattern_code = getattr(settings, "IRANPAYAMAK_PATTERN_CODE", "")
    line_number = getattr(settings, "IRANPAYAMAK_LINE_NUMBER", "")
    attr_name = getattr(settings, "IRANPAYAMAK_OTP_ATTR", "code")
    proxies = getattr(settings, "IRANPAYAMAK_PROXIES", None)

    if settings.DEBUG and not api_key:
        logger.info("DEV IRANPAYAMAK OTP -> phone=%s code=%s", phone, code)
        return True

    url = "https://api.iranpayamak.com/ws/v1/sms/pattern"
    headers = {
        "Api-Key": api_key,
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    payload = {
        "code": str(pattern_code),
        "attributes": {
            str(attr_name): str(code),
        },
        "recipient": str(phone),
        "line_number": str(line_number),
        "number_format": "english",
    }

    try:
        response = requests.post(
            url,
            headers=headers,
            json=payload,
            proxies=proxies,
            timeout=(4, 8),
        )
        body_text = response.text

        try:
            data = response.json()
        except ValueError:
            data = None

        if response.status_code in (200, 201):
            if isinstance(data, dict) and data.get("status") == "error":
                logger.error(
                    "IranPayamak pattern error body | phone=%s | line=%s | attr=%s | resp=%s",
                    phone,
                    line_number,
                    attr_name,
                    data,
                )
                return False

            if isinstance(data, dict) and data.get("warnings"):
                logger.warning(
                    "IranPayamak pattern warnings | phone=%s | line=%s | warnings=%s",
                    phone,
                    line_number,
                    data.get("warnings"),
                )

            logger.info("IranPayamak OTP sent | phone=%s | resp=%s", phone, data or body_text)
            return True

        logger.error(
            "IranPayamak pattern failed | status=%s | phone=%s | line=%s | attr=%s | body=%s",
            response.status_code,
            phone,
            line_number,
            attr_name,
            body_text,
        )
        return False

    except Exception:
        logger.exception("Error while sending OTP via IranPayamak to %s", phone)
        return False