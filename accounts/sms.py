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


def send_order_status_sms(order) -> bool:
    """ارسال پیامک وضعیت سفارش از طریق sms.ir."""
    phone = (getattr(order, "phone", "") or "").strip()
    if not phone:
        logger.warning("Order #%s has no phone number for SMS", order.id)
        return False

    api_key = getattr(settings, "SMSIR_API_KEY", "").strip()
    template_id = int(getattr(settings, "SMSIR_ORDER_TEMPLATE_ID", 0) or 0)
    status_label = order.get_status_display() if hasattr(order, "get_status_display") else str(order.status)

    if settings.DEBUG and not api_key:
        logger.info(
            "DEV Order SMS -> order=%s phone=%s status=%s (%s)",
            order.id,
            phone,
            order.status,
            status_label,
        )
        return True

    if not api_key or not template_id:
        logger.error(
            "sms.ir order config missing | order=%s | status=%s | template_id=%s",
            order.id,
            order.status,
            template_id,
        )
        return False

    parameters = [
        {"name": "ORDERID", "value": str(order.id)},
        {"name": "STATUS", "value": str(status_label)},
    ]

    client = SmsIr(api_key=api_key)
    try:
        response = client.send_verify_code(
            number=str(phone),
            template_id=template_id,
            parameters=parameters,
        )
        status_code = getattr(response, "status_code", None)
        if status_code in (200, 201):
            logger.info(
                "Order SMS sent | order=%s | phone=%s | status=%s | tpl=%s | http=%s",
                order.id,
                phone,
                order.status,
                template_id,
                status_code,
            )
            return True

        body = getattr(response, "text", None) or str(response)
        logger.error(
            "Order SMS failed | order=%s | phone=%s | status=%s | tpl=%s | http=%s | body=%s",
            order.id,
            phone,
            order.status,
            template_id,
            status_code,
            body,
        )
        return False
    except Exception:
        logger.exception("Error while sending order SMS for order #%s", order.id)
        return False


def send_admin_support_alert_sms(phone: str, message_text: str) -> bool:
    """ارسال پیامک متن‌باز (بدون قالب) برای اطلاع‌رسانی پیام جدید پشتیبانی به ادمین."""
    target_phone = (phone or "").strip()
    if not target_phone:
        return False

    api_key = getattr(settings, "SMSIR_API_KEY", "").strip()
    line_number = getattr(settings, "SMSIR_LINE_NUMBER", None)

    if settings.DEBUG and not api_key:
        logger.info("DEV Support Alert SMS -> phone=%s text=%s", target_phone, message_text)
        return True

    if not api_key or not line_number:
        logger.warning(
            "sms.ir free-text alert skipped (missing api_key or SMSIR_LINE_NUMBER) | phone=%s",
            target_phone,
        )
        return False

    client = SmsIr(api_key=api_key)
    try:
        response = client.send_bulk(
            message_text=str(message_text),
            mobiles=[target_phone],
            line_number=int(line_number),
        )
        status_code = getattr(response, "status_code", None)
        if status_code in (200, 201):
            logger.info("Support alert SMS sent | phone=%s | http=%s", target_phone, status_code)
            return True

        body = getattr(response, "text", None) or str(response)
        logger.error(
            "Support alert SMS failed | phone=%s | http=%s | body=%s",
            target_phone,
            status_code,
            body,
        )
        return False
    except Exception:
        logger.exception("Error while sending free-text support SMS to %s", target_phone)
        return False