import logging
from django.conf import settings
from sms_ir import SmsIr

logger = logging.getLogger(__name__)


def send_login_otp(phone: str, code: str) -> bool:
    """ارسال کد تایید ورود از طریق پکیج smsir-python."""
    api_key = getattr(settings, "SMSIR_API_KEY", "").strip()
    template_id = int(getattr(settings, "SMSIR_TEMPLATE_ID", 0) or 0)
    param_name = getattr(settings, "SMSIR_OTP_PARAM_NAME", "CODE").strip() or "CODE"

    if settings.DEBUG and not api_key:
        logger.info("DEV SMS.IR OTP -> phone=%s code=%s", phone, code)
        return True

    if not api_key or not template_id:
        logger.error(
            "sms.ir configuration missing | api_key_set=%s | template_id=%s",
            bool(api_key),
            template_id,
        )
        return False

    client = SmsIr(api_key=api_key)
    parameters = [
        {
            "name": str(param_name),
            "value": str(code),
        }
    ]

    try:
        response = client.send_verify_code(
            number=str(phone),
            template_id=template_id,
            parameters=parameters,
        )
        status_code = getattr(response, "status_code", None)

        if status_code in (200, 201):
            logger.info(
                "sms.ir OTP sent | phone=%s | template_id=%s | status=%s",
                phone,
                template_id,
                status_code,
            )
            return True

        body = getattr(response, "text", None) or str(response)
        logger.error(
            "sms.ir OTP failed | phone=%s | template_id=%s | status=%s | body=%s",
            phone,
            template_id,
            status_code,
            body,
        )
        return False

    except Exception:
        logger.exception("Error while sending OTP via sms.ir to %s", phone)
        return False