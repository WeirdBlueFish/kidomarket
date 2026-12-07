from django.db import models
from orders.models import Order


class ZibalTransaction(models.Model):
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name="zibal_transactions",
        verbose_name="سفارش",
    )
    track_id = models.CharField(
        max_length=100,
        unique=True,
        verbose_name="شماره پیگیری زیبال (Track ID)",
    )
    amount_rial = models.PositiveBigIntegerField(verbose_name="مبلغ (ریال)")
    ref_number = models.CharField(
        max_length=100,
        blank=True,
        null=True,
        verbose_name="شماره مرجع بانکی",
    )
    card_number = models.CharField(
        max_length=30,
        blank=True,
        null=True,
        verbose_name="شماره کارت پرداخت‌کننده",
    )
    status = models.IntegerField(blank=True, null=True, verbose_name="کد وضعیت")
    is_verified = models.BooleanField(default=False, verbose_name="تایید شده")
    created_at = models.DateTimeField(auto_now_add=True, verbose_name="تاریخ ایجاد")

    class Meta:
        ordering = ["-created_at"]
        verbose_name = "تراکنش زیبال"
        verbose_name_plural = "تراکنش‌های زیبال"

    def __str__(self):
        return f"سفارش #{self.order.id} - {self.track_id}"