from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.admin.views.decorators import staff_member_required
from django.core.paginator import Paginator
from products.models import StockNotification
from orders.models import Order, OrderItem
from products.models import Products, ProductImage, ProductSize
from django.contrib.auth.models import User
from django.db.models import Q
from django import forms
import json
import datetime
from django.utils import timezone
from coupens.models import Coupon
from coupens.forms import CouponAdminForm
from django.contrib import messages
from orders.models import ShippingSetting
from core.telegram_utils import post_product_to_channel
from accounts.sms import send_order_status_sms

@staff_member_required
def dashboard_home(request):
    # دریافت تعداد کل محصولات از کلاسی که تعریف کرده‌اید
    total_products_count = Products.objects.count()
    
    # بعداً می‌توانید سفارشات را فیلتر کنید
    # boy_orders_count = OrderItem.objects.filter(product__gender='boy').count()
    # girl_orders_count = OrderItem.objects.filter(product__gender='girl').count()

    context = {
        'total_products': total_products_count,
        # 'total_income': ...,
        # 'boy_orders': ...,
        # 'girl_orders': ...,
    }
    
    return render(request, 'dashboard/index.html', context)


@staff_member_required
def dashboard_product_list(request):
    query = request.GET.get('q', '')
    
    # دریافت محصولات و اعمال جستجو در صورت وجود کلمه کلیدی
    if query:
        products_list = Products.objects.filter(
            Q(name__icontains=query) | Q(description__icontains=query)
        ).order_by('-id')
    else:
        products_list = Products.objects.all().order_by('-id')
        
    # صفحه‌بندی (نمایش ۱۵ محصول در هر صفحه)
    paginator = Paginator(products_list, 15)
    page_number = request.GET.get('page')
    products = paginator.get_page(page_number)
    
    context = {
        'products': products,
    }
    return render(request, 'dashboard/product_list.html', context)

class ProductForm(forms.ModelForm):
    class Meta:
        model = Products
        fields = ['name', 'description', 'category', 'price', 'gender', 'min_age', 'max_age', 'image']
        labels = {
            'name': 'نام محصول',
            'description': 'توضیحات کامل',
            'category': 'دسته بندی',
            'price': 'قیمت پایه (تومان)',
            'gender': 'شعبه / جنسیت',
            'min_age': 'حداقل سن (سال)',
            'max_age': 'حداکثر سن (سال)',
            'image': 'تصویر محصول',
        }

@staff_member_required
def dashboard_product_add(request):
    if request.method == 'POST':
        # از request.FILES برای دریافت تصویر آپلود شده استفاده می‌کنیم
        form = ProductForm(request.POST, request.FILES)
        if form.is_valid():
            form.save()
            return redirect('dashboard_product_list')
    else:
        form = ProductForm()

        
        
    return render(request, 'dashboard/product_form.html', {'form': form})


@staff_member_required
def dashboard_product_edit(request, pk):
    # پیدا کردن محصول یا نمایش ارور ۴۰۴
    product = get_object_or_404(Products, pk=pk)
    
    if request.method == 'POST':
        # آرگومان instance باعث می‌شود اطلاعات قبلی جایگزین شود نه اینکه محصول جدیدی بسازد
        form = ProductForm(request.POST, request.FILES, instance=product)
        if form.is_valid():
            form.save()
            return redirect('dashboard_product_list')
    else:
        form = ProductForm(instance=product)
        
    return render(request, 'dashboard/product_form.html', {'form': form, 'is_edit': True})

@staff_member_required
def dashboard_product_delete(request, pk):
    product = get_object_or_404(Products, pk=pk)
    if request.method == 'POST':
        product.delete()
        return redirect('dashboard_product_list')
    return render(request, 'dashboard/product_confirm_delete.html', {'product': product})

# ایمپورت مدل سفارشات (مسیر را بر اساس نام اپلیکیشن سفارشات خود تنظیم کنید)
from orders.models import Order 

@staff_member_required
def dashboard_order_list(request):
    # دریافت تمامی سفارشات، از جدیدترین به قدیمی‌ترین
    orders_list = Order.objects.all().order_by('-created')
    
    # صفحه‌بندی (۱۵ سفارش در هر صفحه)
    paginator = Paginator(orders_list, 15)
    page_number = request.GET.get('page')
    orders = paginator.get_page(page_number)
    
    context = {
        'orders': orders,
    }
    return render(request, 'dashboard/order_list.html', context)


@staff_member_required
def dashboard_order_detail(request, pk):
    order = get_object_or_404(Order, id=pk)

    if request.method == 'POST':
        old_status = order.status
        new_status = request.POST.get('status')
        tracking_code = request.POST.get('tracking_code', '').strip()
        valid_statuses = [choice[0] for choice in Order.STATUS_CHOICES]

        status_changed = False
        if new_status in valid_statuses:
            status_changed = (new_status != old_status)
            order.status = new_status

        order.tracking_code = tracking_code if tracking_code else None
        order.save()

        if status_changed:
            try:
                send_order_status_sms(order)
            except Exception as e:
                print(f"Order status SMS error in dashboard: {e}")

        messages.success(request, 'وضعیت سفارش و کد رهگیری با موفقیت ذخیره شد.')
        return redirect('dashboard_order_detail', pk=order.id)

    return render(request, 'dashboard/order_detail.html', {'order': order})


@staff_member_required
def dashboard_home(request):
    successful_orders = Order.objects.filter(paid=True)
    total_income = sum(order.get_total_cost() for order in successful_orders)
    total_products = Products.objects.count()
    
    boy_orders = OrderItem.objects.filter(order__paid=True, product__gender='boy').count()
    girl_orders = OrderItem.objects.filter(order__paid=True, product__gender='girl').count()
    
    # ۵ سفارش اخیر
    recent_orders = Order.objects.all().order_by('-created')[:5]

    # محاسبه داده‌های نمودار برای ۷ روز گذشته
    today = timezone.now().date()
    persian_weekdays = {0: 'دوشنبه', 1: 'سه‌شنبه', 2: 'چهارشنبه', 3: 'پنجشنبه', 4: 'جمعه', 5: 'شنبه', 6: 'یکشنبه'}
    
    days_labels = []
    girl_sales_data = []
    boy_sales_data = []

    for i in range(6, -1, -1):
        target_day = today - datetime.timedelta(days=i)
        days_labels.append(persian_weekdays[target_day.weekday()])
        
        girl_sales_data.append(OrderItem.objects.filter(
            order__paid=True,
            order__created__date=target_day,
            product__gender='girl'
        ).count())
        
        boy_sales_data.append(OrderItem.objects.filter(
            order__paid=True,
            order__created__date=target_day,
            product__gender='boy'
        ).count())

    context = {
        'total_income': f"{total_income:,}",
        'total_products': total_products,
        'boy_orders': boy_orders,
        'girl_orders': girl_orders,
        'recent_orders': recent_orders,
        # ارسال داده‌ها به صورت JSON برای استفاده در جاوااسکریپت
        'days_labels': json.dumps(days_labels),
        'girl_sales_data': json.dumps(girl_sales_data),
        'boy_sales_data': json.dumps(boy_sales_data),
    }
    return render(request, 'dashboard/index.html', context)


@staff_member_required
def dashboard_user_list(request):
    # دریافت همه کاربران، جدیدترین‌ها در ابتدا
    users_list = User.objects.all().order_by('-date_joined')
    
    # صفحه‌بندی (۱۵ کاربر در هر صفحه)
    paginator = Paginator(users_list, 15)
    page_number = request.GET.get('page')
    users = paginator.get_page(page_number)
    
    context = {
        'users': users,
    }
    return render(request, 'dashboard/user_list.html', context)


@staff_member_required
def dashboard_product_create(request):
    if request.method == 'POST':
        # ۱. ذخیره محصول اصلی
        product = Products.objects.create(
            name=request.POST.get('name'),
            price=int(request.POST.get('price') or 0),
            description=request.POST.get('description'),
            min_age=request.POST.get('min_age') or 0,
            max_age=request.POST.get('max_age') or 0,
            gender=request.POST.get('gender')
        )
        
        # ۲. ذخیره گالری تصاویر
        images = request.FILES.getlist('images')
        for img in images:
            ProductImage.objects.create(product=product, image=img)
            
        # ۳. دریافت و ذخیره سایزها از فرم داینامیک
        size_names = request.POST.getlist('size_name[]')
        size_prices = request.POST.getlist('size_price[]')
        size_stocks = request.POST.getlist('size_stock[]')
        size_min_heights = request.POST.getlist('size_min_height[]')
        size_max_heights = request.POST.getlist('size_max_height[]')
        size_features = request.POST.getlist('size_feature[]')

        for i in range(len(size_names)):
            if size_names[i].strip():  # بررسی خالی نبودن نام سایز
                ProductSize.objects.create(
                    product=product,
                    name=size_names[i],
                    # استفاده از if برای جلوگیری از خطای استرینگ خالی ("")
                    price=size_prices[i] if size_prices[i].strip() else product.price,
                    stock=size_stocks[i] if size_stocks[i].strip() else 0,
                    min_height=size_min_heights[i] if size_min_heights[i].strip() else None,
                    max_height=size_max_heights[i] if size_max_heights[i].strip() else None,
                    features=size_features[i] if i < len(size_features) and size_features[i].strip() else None
                )
        # انتشار خودکار محصول در کانال تلگرام
        if request.POST.get('post_to_telegram') == 'on':
            post_product_to_channel(product)

        return redirect('dashboard_product_list')
        
    return render(request, 'dashboard/product_create.html')

# این ۴ تابع را به انتهای فایل اضافه کنید:
@staff_member_required
def dashboard_coupon_list(request):
    coupons = Coupon.objects.all().order_by('-valid_from')
    return render(request, 'dashboard/coupon_list.html', {'coupons': coupons})

@staff_member_required
def dashboard_coupon_create(request):
    if request.method == 'POST':
        form = CouponAdminForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('dashboard_coupon_list')
    else:
        form = CouponAdminForm()
    return render(request, 'dashboard/coupon_form.html', {'form': form, 'title': 'افزودن کد تخفیف جدید'})

@staff_member_required
def dashboard_coupon_edit(request, coupon_id):
    coupon = get_object_or_404(Coupon, id=coupon_id)
    if request.method == 'POST':
        form = CouponAdminForm(request.POST, instance=coupon)
        if form.is_valid():
            form.save()
            return redirect('dashboard_coupon_list')
    else:
        form = CouponAdminForm(instance=coupon)
    return render(request, 'dashboard/coupon_form.html', {'form': form, 'coupon': coupon, 'title': f'ویرایش کد: {coupon.code}'})

@staff_member_required
def dashboard_coupon_delete(request, coupon_id):
    coupon = get_object_or_404(Coupon, id=coupon_id)
    if request.method == 'POST':
        coupon.delete()
        return redirect('dashboard_coupon_list')
    return render(request, 'dashboard/coupon_confirm_delete.html', {'coupon': coupon})


@staff_member_required
def dashboard_notification_list(request):
    notifications = StockNotification.objects.select_related('size', 'size__product').order_by('notified', '-created_at')
    return render(request, 'dashboard/notification_list.html', {'notifications': notifications})

@staff_member_required
def dashboard_notification_toggle(request, pk):
    notif = get_object_or_404(StockNotification, id=pk)
    notif.notified = not notif.notified
    notif.save()
    return redirect('dashboard_notification_list')



@staff_member_required
def dashboard_shipping_settings(request):
    setting = ShippingSetting.get_settings()

    if request.method == 'POST':
        try:
            shipping_cost = int(request.POST.get('shipping_cost', 0))
            free_threshold = int(request.POST.get('free_shipping_threshold', 0))

            if shipping_cost < 0 or free_threshold < 0:
                messages.error(request, 'مبالغ وارد شده نمی‌توانند منفی باشند.')
            else:
                setting.shipping_cost = shipping_cost
                setting.free_shipping_threshold = free_threshold
                setting.save()
                messages.success(request, 'تنظیمات هزینه ارسال با موفقیت ذخیره شد.')
                return redirect('dashboard_shipping_settings')
        except ValueError:
            messages.error(request, 'لطفاً فقط عدد معتبر وارد کنید.')

    return render(request, 'dashboard/shipping_settings.html', {'setting': setting})

from django.db.models import Exists, OuterRef, Q
from support.models import ChatMessage, ChatSession

open_tickets = (
    ChatSession.objects.filter(is_open=True)
    .prefetch_related("messages")
    .annotate(
        has_unanswered_customer_msg=Exists(
            ChatMessage.objects.filter(
                session=OuterRef("pk"),
                sender="customer",
                id__gt=OuterRef("messages__id"),
            )
        )
    )
    .order_by("-updated_at", "-id")
)

from django.contrib import messages
from django.contrib.auth.decorators import login_required, user_passes_test
from django.db.models import Exists, OuterRef, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from support.models import ChatMessage, ChatSession


def _is_staff(user):
    return bool(user and user.is_authenticated and (user.is_staff or user.is_superuser))


def get_unanswered_tickets_count():
    """تعداد نشست‌های بازی که آخرین پیامشان از طرف مشتری بوده است."""
    last_msg_sender = (
        ChatMessage.objects.filter(session=OuterRef("pk"))
        .order_by("-id")
        .values("sender")[:1]
    )
    return (
        ChatSession.objects.filter(is_open=True)
        .annotate(last_sender=last_msg_sender)
        .filter(last_sender="customer")
        .count()
    )


@login_required
@user_passes_test(_is_staff)
def dashboard_support_list(request):
    status_filter = request.GET.get("status", "open")  # open | closed | all
    q = (request.GET.get("q") or "").strip()

    last_msg_sender = (
        ChatMessage.objects.filter(session=OuterRef("pk"))
        .order_by("-id")
        .values("sender")[:1]
    )

    qs = (
        ChatSession.objects.select_related("user")
        .prefetch_related("messages")
        .annotate(
            last_sender=last_msg_sender,
            needs_reply=Exists(
                ChatMessage.objects.filter(
                    session=OuterRef("pk"),
                    id=OuterRef("messages__id"),
                )
            ),
        )
    )

    if status_filter == "open":
        qs = qs.filter(is_open=True)
    elif status_filter == "closed":
        qs = qs.filter(is_open=False)

    if q:
        qs = qs.filter(
            Q(id__icontains=q)
            | Q(customer_name__icontains=q)
            | Q(phone__icontains=q)
            | Q(messages__text__icontains=q)
        ).distinct()

    tickets = list(qs.order_by("-updated_at", "-id"))
    for t in tickets:
        msgs = list(t.messages.all())
        t.last_msg = msgs[-1] if msgs else None
        t.awaiting_admin = bool(t.is_open and t.last_msg and t.last_msg.sender == "customer")

    selected_id = request.GET.get("ticket")
    selected_ticket = None
    if selected_id and selected_id.isdigit():
        selected_ticket = get_object_or_404(
            ChatSession.objects.prefetch_related("messages"),
            id=int(selected_id),
        )
    elif tickets:
        selected_ticket = tickets[0]

    return render(
        request,
        "dashboard/support_tickets.html",
        {
            "tickets": tickets,
            "selected_ticket": selected_ticket,
            "status_filter": status_filter,
            "search_query": q,
            "unanswered_tickets_count": get_unanswered_tickets_count(),
        },
    )


@login_required
@user_passes_test(_is_staff)
@require_POST
def dashboard_support_toggle_status(request, session_id):
    session = get_object_or_404(ChatSession, id=session_id)
    session.is_open = not session.is_open
    session.updated_at = timezone.now()
    session.save(update_fields=["is_open", "updated_at"])
    messages.success(
        request,
        f"وضعیت تیکت #{session.id} به «{'باز' if session.is_open else 'بسته'}» تغییر کرد.",
    )
    return redirect(f"/dashboard/support/?ticket={session.id}")