import random
import re
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.core.cache import cache
from django.shortcuts import render, redirect, get_object_or_404
from django.utils.crypto import get_random_string
from django.views.decorators.http import require_POST
import jdatetime

from orders.models import Order
from .models import UserProfile, Child
from .sms import send_login_otp

MOBILE_RE = re.compile(r"^09\d{9}$")


def _normalize_phone(raw_phone: str) -> str:
    digits = re.sub(r"\D", "", raw_phone or "")
    if digits.startswith("98") and len(digits) == 12:
        digits = "0" + digits[2:]
    return digits


def _get_or_create_user_by_phone(phone: str) -> User:
    profile = UserProfile.objects.select_related("user").filter(phone=phone).first()
    if profile and profile.user:
        return profile.user

    user = User.objects.filter(username=phone).first()
    if not user:
        base_username = phone
        username = base_username
        while User.objects.filter(username=username).exists():
            username = f"{phone}_{get_random_string(4).lower()}"
        user = User.objects.create_user(username=username)

    UserProfile.objects.get_or_create(user=user, defaults={"phone": phone})
    return user


def login_view(request):
    """مرحله ۱ ورود پیامکی: دریافت شماره موبایل و ارسال کد تایید."""
    if request.user.is_authenticated:
        return redirect("product_list")

    next_url = request.POST.get("next") or request.GET.get("next") or ""
    phone_value = ""

    if request.method == "POST":
        phone = _normalize_phone(request.POST.get("phone", ""))
        phone_value = phone

        if not MOBILE_RE.match(phone):
            messages.error(request, "لطفاً شماره موبایل معتبر ۱۱ رقمی (مانند 09123456789) وارد کنید.")
            return render(request, "accounts/login.html", {"phone": phone_value, "next": next_url})

        cooldown_key = f"otp_cooldown:{phone}"
        if cache.get(cooldown_key):
            request.session["otp_phone"] = phone
            request.session["otp_next"] = next_url
            messages.warning(request, "کد تایید اخیراً ارسال شده است. در صورت نیاز پس از پایان مهلت دوباره درخواست دهید.")
            return redirect("accounts:verify_otp")

        code = f"{random.randint(10000, 99999)}"
        cache.set(f"otp_data:{phone}", {"code": code, "attempts": 0}, timeout=120)
        cache.set(cooldown_key, "1", timeout=60)

        if not send_login_otp(phone=phone, code=code):
            cache.delete(f"otp_data:{phone}")
            cache.delete(cooldown_key)
            messages.error(request, "ارسال پیامک با خطا مواجه شد. لطفاً دوباره تلاش کنید.")
            return render(request, "accounts/login.html", {"phone": phone_value, "next": next_url})

        request.session["otp_phone"] = phone
        request.session["otp_next"] = next_url
        messages.success(request, f"کد تایید به شماره {phone} ارسال شد.")
        return redirect("accounts:verify_otp")

    return render(request, "accounts/login.html", {"phone": phone_value, "next": next_url})


def verify_otp_view(request):
    """مرحله ۲ ورود پیامکی: تایید کد پیامکی و ورود به حساب."""
    if request.user.is_authenticated:
        return redirect("product_list")

    phone = request.session.get("otp_phone")
    if not phone:
        return redirect("accounts:login")

    next_url = request.session.get("otp_next") or ""

    if request.method == "POST":
        if "change_phone" in request.POST:
            request.session.pop("otp_phone", None)
            return redirect("accounts:login")

        if "resend_code" in request.POST:
            if cache.get(f"otp_cooldown:{phone}"):
                messages.warning(request, "لطفاً کمی صبر کنید و سپس درخواست ارسال مجدد دهید.")
            else:
                code = f"{random.randint(10000, 99999)}"
                cache.set(f"otp_data:{phone}", {"code": code, "attempts": 0}, timeout=120)
                cache.set(f"otp_cooldown:{phone}", "1", timeout=60)
                if send_login_otp(phone=phone, code=code):
                    messages.success(request, "کد جدید برای شما پیامک شد.")
                else:
                    messages.error(request, "ارسال مجدد پیامک ناموفق بود.")
            return redirect("accounts:verify_otp")

        entered_code = (request.POST.get("code") or "").strip()
        otp_key = f"otp_data:{phone}"
        record = cache.get(otp_key)

        if not record:
            messages.error(request, "کد تایید منقضی شده است. لطفاً کد جدید دریافت کنید.")
            return render(request, "accounts/verify_otp.html", {"phone": phone, "next": next_url})

        if record["attempts"] >= 5:
            cache.delete(otp_key)
            messages.error(request, "تعداد تلاش‌های ناموفق بیش از حد مجاز است. کد جدید بگیرید.")
            return render(request, "accounts/verify_otp.html", {"phone": phone, "next": next_url})

        if entered_code != record["code"]:
            record["attempts"] += 1
            cache.set(otp_key, record, timeout=120)
            messages.error(request, "کد واردشده نادرست است.")
            return render(request, "accounts/verify_otp.html", {"phone": phone, "next": next_url})

        cache.delete(otp_key)
        cache.delete(f"otp_cooldown:{phone}")

        user = _get_or_create_user_by_phone(phone)
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")

        request.session.pop("otp_phone", None)
        request.session.pop("otp_next", None)

        messages.success(request, "با موفقیت وارد حساب کاربری شدید.")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect("product_list")

    return render(request, "accounts/verify_otp.html", {"phone": phone, "next": next_url})


@require_POST
def logout_view(request):
    logout(request)
    messages.info(request, "از حساب کاربری خود خارج شدید.")
    return redirect("product_list")


@login_required
def profile_view(request):
    profile, created = UserProfile.objects.get_or_create(user=request.user)

    if request.method == 'POST':
        request.user.first_name = request.POST.get('first_name', '')
        request.user.last_name = request.POST.get('last_name', '')
        request.user.save()

        profile.phone = request.POST.get('phone', '')
        profile.address = request.POST.get('address', '')
        profile.save()

        messages.success(request, 'اطلاعات پروفایل با موفقیت ذخیره شد.')
        return redirect('accounts:profile')

    return render(request, 'accounts/profile.html', {'profile': profile})


@login_required
def orders_view(request):
    orders = Order.objects.filter(user=request.user, paid=True).order_by('-created')
    return render(request, 'accounts/profile_orders.html', {'orders': orders})


@login_required
def children_view(request):
    if request.method == 'POST':
        name = request.POST.get('name')
        gender = request.POST.get('gender', 'boy')
        body_type = request.POST.get('body_type', 'normal')
        shamsi_date = request.POST.get('birth_date')

        height = request.POST.get('height') or None
        weight = request.POST.get('weight') or None
        chest = request.POST.get('chest') or None

        if name and shamsi_date:
            en_shamsi = shamsi_date.translate(str.maketrans('۰۱۲۳۴۵۶۷۸۹', '0123456789'))
            year, month, day = map(int, en_shamsi.split('/'))
            gregorian_date = jdatetime.date(year, month, day).togregorian()

            Child.objects.create(
                user=request.user,
                name=name,
                gender=gender,
                body_type=body_type,
                birth_date=gregorian_date,
                height=height,
                weight=weight,
                chest=chest
            )
        return redirect('accounts:profile_children')

    children = request.user.children.all().order_by('-id')
    for child in children:
        child.birthday_coupon = child.get_or_create_birthday_coupon(discount_percent=15)

    return render(request, 'accounts/profile_children.html', {'children': children})


@login_required
def child_edit_view(request, child_id):
    child = get_object_or_404(Child, id=child_id, user=request.user)
    if request.method == 'POST':
        child.gender = request.POST.get('gender', child.gender)
        child.body_type = request.POST.get('body_type', child.body_type)
        child.height = request.POST.get('height') or None
        child.weight = request.POST.get('weight') or None
        child.chest = request.POST.get('chest') or None
        child.save()
    return redirect('accounts:profile_children')


@login_required
def order_detail_view(request, order_id):
    order = get_object_or_404(Order, id=order_id, user=request.user)
    return render(request, 'accounts/profile_order_detail.html', {'order': order})