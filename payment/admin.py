from django.contrib import admin
from .models import ZibalTransaction


@admin.register(ZibalTransaction)
class ZibalTransactionAdmin(admin.ModelAdmin):
    list_display = ("order", "track_id", "amount_rial", "is_verified", "ref_number", "created_at")
    list_filter = ("is_verified", "created_at")
    search_fields = ("track_id", "ref_number", "order__id")