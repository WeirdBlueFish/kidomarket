from django.db import models
from django.contrib.auth.models import User


class ChatSession(models.Model):
    user = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='chat_sessions',
        verbose_name="کاربر"
    )
    session_key = models.CharField(
        max_length=100,
        db_index=True,
        verbose_name="شناسه نشست مهمان"
    )
    customer_name = models.CharField(
        max_length=100,
        blank=True,
        default="مهمان",
        verbose_name="نام مشتری"
    )
    phone = models.CharField(
        max_length=15,
        blank=True,
        null=True,
        verbose_name="شماره تماس"
    )
    is_open = models.BooleanField(
        default=True,
        verbose_name="گفتگو باز است"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="زمان شروع"
    )
    updated_at = models.DateTimeField(
        auto_now=True,
        verbose_name="آخرین فعالیت"
    )

    class Meta:
        ordering = ('-updated_at',)
        verbose_name = "نشست پشتیبانی"
        verbose_name_plural = "نشست‌های پشتیبانی"

    def __str__(self):
        target = self.user.username if self.user else self.session_key[:10]
        return f"تیکت #{self.id} - {self.customer_name} ({target})"


class ChatMessage(models.Model):
    SENDER_CHOICES = (
        ('customer', 'مشتری'),
        ('support', 'پشتیبانی'),
    )

    session = models.ForeignKey(
        ChatSession,
        on_delete=models.CASCADE,
        related_name='messages',
        verbose_name="نشست"
    )
    sender = models.CharField(
        max_length=10,
        choices=SENDER_CHOICES,
        verbose_name="فرستنده"
    )
    text = models.TextField(
        verbose_name="متن پیام"
    )
    # شناسه پیام ارسال‌شده در تلگرام برای شناسایی پاسخ‌ها از طریق Reply
    telegram_message_id = models.BigIntegerField(
        blank=True,
        null=True,
        db_index=True,
        verbose_name="شناسه پیام تلگرام"
    )
    is_read_by_customer = models.BooleanField(
        default=False,
        verbose_name="خوانده‌شده توسط مشتری"
    )
    created_at = models.DateTimeField(
        auto_now_add=True,
        verbose_name="زمان ارسال"
    )

    class Meta:
        ordering = ('created_at',)
        verbose_name = "پیام پشتیبانی"
        verbose_name_plural = "پیام‌های پشتیبانی"

    def __str__(self):
        return f"[{self.get_sender_display()}] #{self.session.id}: {self.text[:35]}"