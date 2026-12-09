import requests
from django.conf import settings
from django.db import transaction
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse

from orders.models import Order
from core.telegram_utils import notify_new_order, notify_low_stock
from .models import ZibalTransaction


def payment_process(request, order_id):
    order = get_object_or_404(Order, id=order_id)

    # اگر سفارش قبلاً پرداخت شده باشد، مستقیم صفحه موفقیت را نشان بده
    if order.paid:
        return render(
            request,
            "payment/result.html",
            {"success": True, "order": order, "message": "این سفارش قبلاً پرداخت شده است."},
        )

    total_price_toman = int(order.get_total_cost())
    amount_rial = total_price_toman * 10  # تبدیل تومان به ریال برای زیبال
    error = None

    if request.method == "POST":
        if "cancel" in request.POST:
            return render(
                request,
                "payment/result.html",
                {"success": False, "order": order, "message": "پرداخت توسط شما لغو شد."},
            )

        callback_url = request.build_absolute_uri(reverse("payment_callback"))
        payload = {
            "merchant": settings.ZIBAL_MERCHANT,
            "amount": amount_rial,
            "callbackUrl": callback_url,
            "orderId": str(order.id),
            "description": f"پرداخت سفارش #{order.id} - فروشگاه کیدومارکت",
        }

        try:
            response = requests.post(
                "https://gateway.zibal.ir/v1/request",
                json=payload,
                timeout=15,
            )
            data = response.json()
        except Exception:
            error = "ارتباط با درگاه پرداخت زیبال برقرار نشد. لطفاً دوباره تلاش کنید."
        else:
            if data.get("result") == 100 and data.get("trackId"):
                track_id = str(data["trackId"])
                ZibalTransaction.objects.create(
                    order=order,
                    track_id=track_id,
                    amount_rial=amount_rial,
                )
                return redirect(f"https://gateway.zibal.ir/start/{track_id}")
            else:
                error = f"خطای درگاه زیبال (کد {data.get('result')}): {data.get('message', 'خطای نامشخص')}"

    return render(
        request,
        "payment/process.html",
        {
            "order": order,
            "total_price": total_price_toman,
            "items": order.items.select_related("product", "product_size").all(),
            "error": error,
        },
    )


def payment_callback(request):
    track_id = request.GET.get("trackId")
    status_param = request.GET.get("status")
    success_param = request.GET.get("success")

    if not track_id:
        return render(
            request,
            "payment/result.html",
            {"success": False, "order": None, "message": "اطلاعات تراکنش از درگاه دریافت نشد."},
        )

    tx = ZibalTransaction.objects.select_related("order").filter(track_id=str(track_id)).first()
    if not tx:
        return render(
            request,
            "payment/result.html",
            {"success": False, "order": None, "message": "تراکنش در سیستم یافت نشد."},
        )

    order = tx.order

    # جلوگیری از کسر مجدد انبار در صورت رفرش کردن صفحه بازگشت
    if tx.is_verified or order.paid:
        return render(
            request,
            "payment/result.html",
            {
                "success": True,
                "order": order,
                "track_id": tx.track_id,
                "ref_number": tx.ref_number,
                "message": "پرداخت این سفارش قبلاً تایید شده است.",
            },
        )

    # اگر کاربر در درگاه انصراف داده یا پرداخت ناموفق بوده
    if success_param != "1":
        tx.status = int(status_param) if status_param and status_param.isdigit() else None
        tx.save(update_fields=["status"])
        return render(
            request,
            "payment/result.html",
            {
                "success": False,
                "order": order,
                "track_id": tx.track_id,
                "message": "تراکنش در درگاه بانکی تکمیل نشد یا لغو گردید.",
            },
        )

    # تایید نهایی تراکنش نزد سرور زیبال (Verify)
    try:
        verify_resp = requests.post(
            "https://gateway.zibal.ir/v1/verify",
            json={
                "merchant": settings.ZIBAL_MERCHANT,
                "trackId": int(tx.track_id),
            },
            timeout=15,
        )
        verify_data = verify_resp.json()
    except Exception:
        return render(
            request,
            "payment/result.html",
            {
                "success": False,
                "order": order,
                "track_id": tx.track_id,
                "message": "خطا در ارتباط با سرور زیبال برای تایید نهایی پرداخت.",
            },
        )

    result_code = verify_data.get("result")

    if result_code == 100:
        with transaction.atomic():
            # قفل کردن رکورد سفارش برای جلوگیری از پردازش هم‌زمان
            locked_order = Order.objects.select_for_update().get(id=order.id)
            if not locked_order.paid:
                locked_order.paid = True
                locked_order.save(update_fields=["paid"])

                # --- منطق کسر از انبار ---
                for item in locked_order.items.all():
                    if item.product_size:
                        size_in_db = item.product_size
                        size_in_db.stock -= item.quantity

                        if size_in_db.stock <= 0:
                            size_in_db.stock = 0
                            notify_low_stock(size_in_db)
                        size_in_db.save()

                # ارسال فاکتور سفارش به ربات مدیریت تلگرام
                notify_new_order(locked_order)

            tx.is_verified = True
            tx.status = int(verify_data.get("status", 1))
            tx.ref_number = str(verify_data.get("refNumber") or "")
            tx.card_number = str(verify_data.get("cardNumber") or "")
            tx.save()

        return render(
            request,
            "payment/result.html",
            {
                "success": True,
                "order": order,
                "track_id": tx.track_id,
                "ref_number": tx.ref_number,
                "message": "پرداخت با موفقیت تایید شد.",
            },
        )

    tx.status = result_code
    tx.save(update_fields=["status"])
    return render(
        request,
        "payment/result.html",
        {
            "success": False,
            "order": order,
            "track_id": tx.track_id,
            "message": f"تایید پرداخت ناموفق بود: {verify_data.get('message', 'خطای نامشخص')}",
        },
    )