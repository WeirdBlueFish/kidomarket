import json
import os
import threading
import requests
from django.conf import settings
from django.db import close_old_connections


def _get_bot_token():
    token = getattr(settings, "TELEGRAM_BOT_TOKEN", "") or os.environ.get("TELEGRAM_BOT_TOKEN", "")
    if not token or token == "توکن_ربات_شما":
        return ""
    return token.strip()


def _get_relay_url():
    relay_url = getattr(settings, "TELEGRAM_RELAY_URL", "") or os.environ.get("TELEGRAM_RELAY_URL", "")
    return relay_url.strip().rstrip("/")


def _get_proxies():
    proxy_url = getattr(settings, "TELEGRAM_PROXY", "") or os.environ.get("TELEGRAM_PROXY", "")
    proxy_url = proxy_url.strip()
    if not proxy_url:
        return None
    return {"http": proxy_url, "https": proxy_url}


def is_telegram_enabled():
    raw = getattr(settings, "TELEGRAM_ENABLED", None)
    if raw is None:
        raw = os.environ.get("TELEGRAM_ENABLED", "")

    explicitly_enabled = False
    if isinstance(raw, bool):
        explicitly_enabled = raw
    elif str(raw).strip().lower() in ("1", "true", "yes", "on"):
        explicitly_enabled = True

    # فعلاً تا زمان داشتن رله یا پروکسی معتبر، غیرفعال نگه داشته می‌شود
    return explicitly_enabled and bool(_get_relay_url() or _get_proxies())


def _post_telegram(method, payload, files=None, timeout=6):
    token = _get_bot_token()
    if not token or not is_telegram_enabled():
        return None

    relay_url = _get_relay_url()
    proxies = _get_proxies()

    try:
        if relay_url:
            relay_data = {
                "method": method,
                "token": token,
                "payload_json": json.dumps(payload, ensure_ascii=False),
            }
            resp = requests.post(
                f"{relay_url}/telegram-send",
                data=relay_data,
                files=files,
                timeout=timeout,
            )
        else:
            url = f"https://api.telegram.org/bot{token}/{method}"
            resp = requests.post(
                url,
                data=payload,
                files=files,
                proxies=proxies,
                timeout=timeout,
            )

        if resp.status_code == 200:
            return resp.json()
        print(f"Telegram API non-200 ({method}): {resp.status_code} - {resp.text[:200]}")
    except Exception as e:
        print(f"Telegram send skipped/failed ({method}): {e}")
    return None


def _send_request(method, payload, files=None):
    if not is_telegram_enabled():
        return
    _post_telegram(method, payload, files=files, timeout=6)


def run_async(func, *args, **kwargs):
    if not is_telegram_enabled():
        return
    thread = threading.Thread(target=func, args=args, kwargs=kwargs, daemon=True)
    thread.start()


# --- ۱. ارسال پیام متنی به ربات مدیریت (ادمین) ---
def send_admin_message(text):
    if not is_telegram_enabled():
        return
    chat_id = getattr(settings, "TELEGRAM_ADMIN_CHAT_ID", "") or os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
    if not chat_id:
        return
    payload = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "HTML",
    }
    run_async(_send_request, "sendMessage", payload)


def notify_new_order(order):
    if not is_telegram_enabled():
        return

    items_lines = []
    for item in order.items.all():
        size_name = item.product_size.name if item.product_size else "-"
        items_lines.append(
            f"▫️ {item.product.name} | سایز: {size_name} | تعداد: {item.quantity}"
        )

    items_text = "\n".join(items_lines)
    total_cost = int(order.get_total_cost())
    admin_link = f"{settings.SITE_URL}/dashboard/orders/{order.id}/"

    text = (
        f"🛍 <b>سفارش جدید پرداخت شد! (#{order.id})</b>\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 <b>مشتری:</b> {order.first_name} {order.last_name}\n"
        f"📞 <b>موبایل:</b> <code>{order.phone}</code>\n"
        f"📍 <b>آدرس:</b> {order.address}\n"
        f"━━━━━━━━━━━━━━\n"
        f"👕 <b>اقلام سفارش:</b>\n{items_text}\n"
        f"━━━━━━━━━━━━━━\n"
        f"🚚 <b>هزینه ارسال:</b> {order.shipping_cost:,} تومان\n"
        f"💰 <b>مبلغ کل پرداختی:</b> <b>{total_cost:,} تومان</b>\n\n"
        f"🔗 <a href='{admin_link}'>مشاهده و مدیریت در داشبورد</a>"
    )
    send_admin_message(text)


def notify_low_stock(size_obj):
    if not is_telegram_enabled():
        return
    text = (
        f"⚠️ <b>هشدار اتمام موجودی!</b>\n\n"
        f"👕 محصول: <b>{size_obj.product.name}</b>\n"
        f"📏 سایز: <b>{size_obj.name}</b>\n"
        f"📦 موجودی فعلی به <b>۰</b> رسید."
    )
    send_admin_message(text)


def notify_stock_request(size_obj, phone):
    if not is_telegram_enabled():
        return
    text = (
        f"🔔 <b>درخواست جدید «خبرم کن»</b>\n\n"
        f"👕 محصول: <b>{size_obj.product.name}</b>\n"
        f"📏 سایز: <b>{size_obj.name}</b>\n"
        f"📞 شماره مشتری: <code>{phone}</code>"
    )
    send_admin_message(text)


# --- ۲. انتشار خودکار محصول در کانال تلگرام ---
def post_product_to_channel(product):
    if not is_telegram_enabled():
        return
    channel_id = getattr(settings, "TELEGRAM_CHANNEL_ID", "") or os.environ.get("TELEGRAM_CHANNEL_ID", "")
    if not channel_id:
        return

    available_sizes = [s.name for s in product.sizes.filter(stock__gt=0)]
    sizes_text = "، ".join(available_sizes) if available_sizes else "مشاهده در سایت"

    product_url = f"{settings.SITE_URL}/products/{product.id}"
    short_desc = (product.description[:180] + "...") if len(product.description) > 180 else product.description

    caption = (
        f"✨ <b>{product.name}</b>\n\n"
        f"🏷 دسته‌بندی: {product.get_gender_display()}\n"
        f"👶 رده سنی: {product.min_age} تا {product.max_age} سال\n"
        f"📏 سایزهای موجود: {sizes_text}\n"
        f"💳 قیمت: <b>{int(product.price):,} تومان</b>\n\n"
        f"📝 {short_desc}\n\n"
        f"👇 برای دیدن عکس‌های بیشتر و ثبت سفارش کلیک کنید:"
    )

    reply_markup = json.dumps({
        "inline_keyboard": [[
            {"text": "🛒 مشاهده و خرید آنلاین", "url": product_url}
        ]]
    })

    first_gallery = product.images.first()
    image_field = first_gallery.image if first_gallery else product.image

    def _publish():
        if image_field:
            img_url = image_field.url
            if img_url.startswith("http"):
                payload = {
                    "chat_id": channel_id,
                    "photo": img_url,
                    "caption": caption,
                    "parse_mode": "HTML",
                    "reply_markup": reply_markup,
                }
                _send_request("sendPhoto", payload)
            else:
                try:
                    with open(image_field.path, "rb") as f:
                        payload = {
                            "chat_id": channel_id,
                            "caption": caption,
                            "parse_mode": "HTML",
                            "reply_markup": reply_markup,
                        }
                        _send_request("sendPhoto", payload, files={"photo": f})
                except Exception as e:
                    print(f"Telegram Local Photo Error: {e}")
        else:
            payload = {
                "chat_id": channel_id,
                "text": caption,
                "parse_mode": "HTML",
                "reply_markup": reply_markup,
            }
            _send_request("sendMessage", payload)

    run_async(_publish)


def send_support_message_to_admin(chat_msg):
    """
    وقتی تلگرام فعال باشد پیام مشتری را به ربات مدیریت می‌فرستد و message_id را ذخیره می‌کند؛
    وقتی غیرفعال باشد بدون تلاش شبکه سریع خارج می‌شود.
    """
    if not is_telegram_enabled():
        return

    chat_id = getattr(settings, "TELEGRAM_ADMIN_CHAT_ID", "") or os.environ.get("TELEGRAM_ADMIN_CHAT_ID", "")
    if not _get_bot_token() or not chat_id:
        return

    session = chat_msg.session
    user_info = f"@{session.user.username}" if session.user else "مهمان"
    phone_text = session.phone or "-"

    text = (
        f"💬 <b>پیام جدید پشتیبانی</b> | تیکت <code>#{session.id}</code>\n"
        f"━━━━━━━━━━━━━━\n"
        f"👤 <b>نام:</b> {session.customer_name} ({user_info})\n"
        f"📞 <b>شماره:</b> <code>{phone_text}</code>\n"
        f"━━━━━━━━━━━━━━\n"
        f"{chat_msg.text}\n\n"
        f"↩️ <i>برای پاسخ دادن، روی همین پیام Reply بزنید.</i>"
    )

    def _task():
        close_old_connections()
        try:
            payload = {
                "chat_id": chat_id,
                "text": text,
                "parse_mode": "HTML",
            }
            data = _post_telegram("sendMessage", payload, timeout=8)
            if isinstance(data, dict) and data.get("ok"):
                tg_msg_id = (data.get("result") or {}).get("message_id")
                if tg_msg_id:
                    chat_msg.telegram_message_id = tg_msg_id
                    chat_msg.save(update_fields=["telegram_message_id"])
        finally:
            close_old_connections()

    run_async(_task)