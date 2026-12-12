import json
import os
import re
import threading
from django.conf import settings
from django.contrib.auth.decorators import login_required, user_passes_test
from django.core.cache import cache
from django.db import close_old_connections
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from core.telegram_utils import is_telegram_enabled, send_support_message_to_admin
from .models import ChatMessage, ChatSession

# تلاش برای ایمپورت توابع پیامک موجود در پروژه (sms.ir)
try:
    from accounts.sms import send_order_status_sms  # noqa: F401
except Exception:
    pass

try:
    from accounts.sms import send_sms as _project_send_sms  # noqa: F401
except Exception:
    _project_send_sms = None


def _is_staff_or_admin(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def _get_or_create_session(request, customer_name="", phone=""):
    if not request.session.session_key:
        request.session.create()
    session_key = request.session.session_key

    user = request.user if request.user.is_authenticated else None

    if user:
        session = ChatSession.objects.filter(user=user, is_open=True).order_by("-updated_at", "-id").first()
        if not session:
            session = ChatSession.objects.filter(session_key=session_key, is_open=True).order_by("-updated_at", "-id").first()
            if session and not session.user:
                session.user = user
                session.save(update_fields=["user"])
    else:
        session = ChatSession.objects.filter(session_key=session_key, is_open=True).order_by("-updated_at", "-id").first()

    if not session:
        default_name = customer_name or (user.get_full_name() or user.username if user else "مهمان")
        default_phone = phone or (getattr(getattr(user, "profile", None), "phone", None) if user else None)
        session = ChatSession.objects.create(
            user=user,
            session_key=session_key,
            customer_name=default_name,
            phone=default_phone,
            is_open=True,
        )
    else:
        updated_fields = []
        if customer_name and (not session.customer_name or session.customer_name == "مهمان"):
            session.customer_name = customer_name
            updated_fields.append("customer_name")
        if phone and not session.phone:
            session.phone = phone
            updated_fields.append("phone")
        if updated_fields:
            session.save(update_fields=updated_fields)

    return session


def _get_admin_support_phone():
    for attr in ("ADMIN_SUPPORT_PHONE", "ADMIN_PHONE", "SMS_ADMIN_PHONE"):
        val = getattr(settings, attr, "") or os.environ.get(attr, "")
        if str(val).strip():
            return str(val).strip()
    return ""


def _send_admin_support_sms(session, msg):
    """
    ارسال پیامک اطلاع‌رسانی پیام جدید پشتیبانی به شماره ادمین در پس‌زمینه.
    """
    admin_phone = _get_admin_support_phone()
    if not admin_phone:
        return

    cooldown = int(getattr(settings, "SUPPORT_SMS_COOLDOWN_SECONDS", 300))
    cache_key = f"support_admin_sms_cooldown_{session.id}"
    if cooldown > 0 and cache.get(cache_key):
        return
    if cooldown > 0:
        cache.set(cache_key, 1, timeout=cooldown)

    customer_label = (session.customer_name or "مهمان").strip()
    phone_label = (session.phone or "-").strip()
    snippet = re.sub(r"\s+", " ", (msg.text or "").strip())[:70]
    sms_text = f"پشتیبانی کیدومارکت - تیکت #{session.id}\n{customer_label} ({phone_label}):\n{snippet}"

    def _worker():
        close_old_connections()
        try:
            if callable(_project_send_sms):
                _project_send_sms(admin_phone, sms_text)
                return

            # fallback مستقیم با API پیامک sms.ir در صورت وجود کلید/خط ارسال
            api_key = getattr(settings, "SMSIR_API_KEY", "") or os.environ.get("SMSIR_API_KEY", "")
            line_number = getattr(settings, "SMSIR_LINE_NUMBER", "") or os.environ.get("SMSIR_LINE_NUMBER", "")
            if api_key and line_number:
                import requests
                headers = {
                    "X-API-KEY": api_key.strip(),
                    "Content-Type": "application/json",
                }
                payload = {
                    "lineNumber": int(line_number),
                    "messageText": sms_text,
                    "mobiles": [admin_phone],
                }
                resp = requests.post(
                    "https://api.sms.ir/v1/send/bulk",
                    json=payload,
                    headers=headers,
                    timeout=6,
                )
                if resp.status_code not in (200, 201):
                    print(f"⚠️ Support Admin SMS non-200: {resp.status_code} - {resp.text[:150]}")
            else:
                print(f"ℹ️ Support Admin SMS skipped: no SMS helper or SMSIR config found.")
        except Exception as e:
            print(f"⚠️ Support Admin SMS failed: {e}")
        finally:
            close_old_connections()

    threading.Thread(target=_worker, daemon=True).start()


def _notify_admin_fallback(session, msg):
    """
    وقتی تلگرام غیرفعال است، پیام را برای بررسی در داشبورد ثبت می‌کند و در صورت تنظیم شماره ادمین، پیامک می‌زند.
    """
    print(f"📩 [Support New Ticket #{session.id}] از {session.customer_name}: {msg.text[:120]}")
    _send_admin_support_sms(session, msg)


@require_POST
def send_message_view(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        data = request.POST

    text = (data.get("message") or "").strip()
    customer_name = (data.get("name") or "").strip()
    phone = (data.get("phone") or "").strip()

    if not text:
        return JsonResponse({"ok": False, "error": "متن پیام نمی‌تواند خالی باشد."}, status=400)

    session = _get_or_create_session(request, customer_name=customer_name, phone=phone)

    msg = ChatMessage.objects.create(
        session=session,
        sender="customer",
        text=text,
        is_read_by_customer=True,
    )
    now = timezone.now()
    ChatSession.objects.filter(id=session.id).update(updated_at=now)

    if is_telegram_enabled():
        try:
            send_support_message_to_admin(msg)
        except Exception as e:
            print(f"Support Telegram skipped/failed: {e}")
            _notify_admin_fallback(session, msg)
    else:
        _notify_admin_fallback(session, msg)

    return JsonResponse({
        "ok": True,
        "ticket_id": session.id,
        "message": {
            "id": msg.id,
            "sender": msg.sender,
            "text": msg.text,
            "created_at": timezone.localtime(msg.created_at).strftime("%H:%M"),
        },
    })


@require_GET
def get_messages_view(request):
    if not request.session.session_key:
        return JsonResponse({"ok": True, "ticket_id": None, "messages": [], "unread_count": 0})

    user = request.user if request.user.is_authenticated else None
    session_key = request.session.session_key

    if user:
        session = (
            ChatSession.objects.filter(user=user, is_open=True).order_by("-updated_at", "-id").first()
            or ChatSession.objects.filter(session_key=session_key, is_open=True).order_by("-updated_at", "-id").first()
        )
    else:
        session = ChatSession.objects.filter(session_key=session_key, is_open=True).order_by("-updated_at", "-id").first()

    if not session:
        return JsonResponse({"ok": True, "ticket_id": None, "messages": [], "unread_count": 0})

    try:
        after_id = int(request.GET.get("after_id", 0))
    except ValueError:
        after_id = 0

    mark_read = request.GET.get("mark_read") == "1"

    qs = session.messages.filter(id__gt=after_id).order_by("id")
    if mark_read:
        session.messages.filter(sender="support", is_read_by_customer=False).update(is_read_by_customer=True)

    unread_count = session.messages.filter(sender="support", is_read_by_customer=False).count()

    messages_data = [
        {
            "id": m.id,
            "sender": m.sender,
            "text": m.text,
            "created_at": timezone.localtime(m.created_at).strftime("%H:%M"),
        }
        for m in qs
    ]

    return JsonResponse({
        "ok": True,
        "ticket_id": session.id,
        "messages": messages_data,
        "unread_count": unread_count,
    })


@login_required
@user_passes_test(_is_staff_or_admin)
@require_POST
def reply_ticket_view(request, session_id):
    session = get_object_or_404(ChatSession, id=session_id)

    try:
        data = json.loads(request.body.decode("utf-8"))
        is_json = True
    except (ValueError, UnicodeDecodeError):
        data = request.POST
        is_json = False

    reply_text = (data.get("reply") or data.get("message") or data.get("text") or "").strip()
    if not reply_text:
        if is_json or request.headers.get("x-requested-with") == "XMLHttpRequest":
            return JsonResponse({"ok": False, "error": "متن پاسخ نمی‌تواند خالی باشد."}, status=400)
        next_url = request.POST.get("next") or reverse("admin:index")
        return redirect(next_url)

    reply_msg = ChatMessage.objects.create(
        session=session,
        sender="support",
        text=reply_text,
        is_read_by_customer=False,
    )
    ChatSession.objects.filter(id=session.id).update(updated_at=timezone.now(), is_open=True)

    if is_json or request.headers.get("x-requested-with") == "XMLHttpRequest":
        return JsonResponse({
            "ok": True,
            "ticket_id": session.id,
            "message": {
                "id": reply_msg.id,
                "sender": reply_msg.sender,
                "text": reply_msg.text,
                "created_at": timezone.localtime(reply_msg.created_at).strftime("%H:%M"),
            },
        })

    next_url = request.POST.get("next") or reverse("admin:index")
    return redirect(next_url)


def _extract_ticket_id_from_reply(reply_to):
    source_text = (reply_to.get("text") or reply_to.get("caption") or "").strip()
    if not source_text:
        return None
    match = re.search(r"تیکت\s*#?(\d+)", source_text)
    if match:
        return int(match.group(1))
    return None


@csrf_exempt
@require_POST
def telegram_webhook(request):
    if not is_telegram_enabled():
        return JsonResponse({"ok": True, "disabled": True})

    close_old_connections()
    try:
        update = json.loads(request.body.decode("utf-8"))
    except (ValueError, UnicodeDecodeError):
        return JsonResponse({"ok": False}, status=400)

    message = update.get("message") or update.get("edited_message")
    if not message:
        return JsonResponse({"ok": True})

    admin_chat_id = str(getattr(settings, "TELEGRAM_ADMIN_CHAT_ID", "")).strip()
    incoming_chat_id = str(message.get("chat", {}).get("id", "")).strip()
    if admin_chat_id and incoming_chat_id != admin_chat_id:
        print(f"⚠️ Telegram Webhook ignored chat_id={incoming_chat_id}, expected={admin_chat_id}")
        return JsonResponse({"ok": True})

    reply_to = message.get("reply_to_message")
    reply_text = (message.get("text") or "").strip()

    if not reply_to or not reply_text:
        return JsonResponse({"ok": True})

    session = None
    replied_msg_id = reply_to.get("message_id")
    if replied_msg_id:
        parent_msg = ChatMessage.objects.filter(telegram_message_id=replied_msg_id).select_related("session").first()
        if parent_msg:
            session = parent_msg.session

    if not session:
        ticket_id = _extract_ticket_id_from_reply(reply_to)
        if ticket_id:
            session = ChatSession.objects.filter(id=ticket_id).first()

    if not session:
        print(f"⚠️ Telegram Reply unmatched: replied_msg_id={replied_msg_id}")
        return JsonResponse({"ok": True})

    ChatMessage.objects.create(
        session=session,
        sender="support",
        text=reply_text,
        is_read_by_customer=False,
    )
    ChatSession.objects.filter(id=session.id).update(updated_at=timezone.now())
    close_old_connections()

    return JsonResponse({"ok": True})