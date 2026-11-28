from django.db import models
import jdatetime
from django.contrib.auth.models import User

class Products(models.Model):
    GENDER_CHOICES = [
        ('boy', 'پسرونه'),
        ('girl', 'دخترونه'),
        ('unisex', 'اسپرت (مشترک)'),
    ]

    name = models.CharField(max_length=200, verbose_name="نام لباس")
    description = models.TextField(verbose_name="توضیحات کامل")
    category = models.ForeignKey('Category', on_delete=models.SET_NULL, null=True, blank=True, related_name='products', verbose_name="دسته بندی")
    price = models.PositiveIntegerField(verbose_name="قیمت (تومان)")
    gender = models.CharField(max_length=10, choices=GENDER_CHOICES, verbose_name="دسته‌بندی")
    min_age = models.PositiveIntegerField(verbose_name="حداقل سن (سال)", default=1)
    max_age = models.PositiveIntegerField(verbose_name="حداکثر سن (سال)", default=16)
    stock = models.PositiveIntegerField(verbose_name="موجودی در انبار", default=0)
    is_active = models.BooleanField(default=True, verbose_name="فعال برای فروش")
    image = models.ImageField(upload_to='products/%Y/%m/', verbose_name="عکس لباس", null=True, blank=True)
    
    class Meta:
        verbose_name = "محصول"
        verbose_name_plural = "محصولات"

    def __str__(self):
        return f"{self.name} ({self.get_gender_display()})"


from django.db import models
from django.utils.text import slugify


class Category(models.Model):
    name = models.CharField(max_length=100, verbose_name='نام دسته‌بندی')
    slug = models.SlugField(max_length=120, unique=True, blank=True, null=True, allow_unicode=True, verbose_name='اسلاگ')
    icon = models.CharField(max_length=30, blank=True, default='', verbose_name='آیکون یا ایموجی')
    parent = models.ForeignKey(
        'self',
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='subcategories',
        verbose_name='دسته والد'
    )
    order = models.PositiveIntegerField(default=0, verbose_name='ترتیب نمایش')
    is_active = models.BooleanField(default=True, verbose_name='فعال')

    class Meta:
        verbose_name = 'دسته‌بندی'
        verbose_name_plural = 'دسته‌بندی‌ها'
        ordering = ['order', 'name']

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name, allow_unicode=True)
            slug = base_slug
            counter = 1
            while Category.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f"{base_slug}-{counter}"
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    def __str__(self):
        path = []
        current = self
        while current is not None:
            path.append(current.name)
            current = current.parent
        return ' ← '.join(reversed(path))

    def get_all_descendants(self):
        descendant_ids = [self.id]
        for child in self.subcategories.filter(is_active=True):
            descendant_ids.extend(child.get_all_descendants())
        return list(dict.fromkeys(descendant_ids))  

class ProductSize(models.Model):
    product = models.ForeignKey(Products, on_delete=models.CASCADE, related_name='sizes', verbose_name='لباس')
    name = models.CharField(max_length=50, verbose_name='نام سایز')

    price = models.PositiveIntegerField(verbose_name='قیمت (تومان)', default=0)
    stock = models.PositiveIntegerField(verbose_name='موجودی', default=0)


    min_height = models.PositiveIntegerField(blank=True, null=True, verbose_name="حداقل قد کودک (سانتی‌متر)")
    max_height = models.PositiveIntegerField(blank=True, null=True, verbose_name="حداکثر قد کودک (سانتی‌متر)")
    
    features = models.TextField(blank=True, null=True, verbose_name="ویژگی‌های ابعاد", help_text="هر ویژگی را در یک خط بنویسید. مثلاً: قد آستین: 40 سانتی‌متر")

    class Meta:
        verbose_name = 'سایز و ابعاد'
        verbose_name_plural = 'سایزها و ابعاد'

    def __str__(self):
        return f"{self.name} - {self.product.name}"

class Comment(models.Model):
    product = models.ForeignKey(Products, on_delete=models.CASCADE, related_name='comments', verbose_name="محصول")
    name = models.CharField(max_length=50, verbose_name="نام شما")
    body = models.TextField(verbose_name="متن نظر")
    created = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ثبت")
    is_active = models.BooleanField(default=False, verbose_name="تایید شده / نمایش داده شود؟")

    rating = models.PositiveSmallIntegerField(default=5, verbose_name="امتیاز")

    class Meta:
        ordering = ('-created',)
        verbose_name = "نظر"
        verbose_name_plural = "نظرات"

    def __str__(self):
        return f"نظر {self.name} روی {self.product.name}"

    def get_jalali(self):
            jalali_date = jdatetime.datetime.fromgregorian(datetime=self.created)
            return jalali_date.strftime("%Y/%m/%d")
    
    get_jalali.short_description = "تاریخ ثبت (شمسی)"

class ProductImage(models.Model):
    product = models.ForeignKey(Products, on_delete=models.CASCADE, related_name='images')
    image = models.ImageField(upload_to='products/gallery/')
    
    def __str__(self):
        return f"عکس برای {self.product.name}"

class StockNotification(models.Model):
    size = models.ForeignKey('ProductSize', on_delete=models.CASCADE, related_name='notifications')
    user = models.ForeignKey(User, on_delete=models.SET_NULL, null=True, blank=True)
    phone = models.CharField(max_length=15, verbose_name="شماره تماس")
    created_at = models.DateTimeField(auto_now_add=True)
    notified = models.BooleanField(default=False, verbose_name="اطلاع‌رسانی شده")

    def __str__(self):
        return f"{self.phone} - {self.size.product.name} ({self.size.name})"