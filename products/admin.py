from django.contrib import admin
from django.db.models import Count
from .models import Products, Category, ProductSize, Comment, ProductImage, StockNotification


class ProductSizeInline(admin.TabularInline):
    model = ProductSize
    extra = 1


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Products)
class ProductAdmin(admin.ModelAdmin):
    list_display = ('name', 'category', 'gender', 'min_age', 'max_age', 'price', 'stock', 'is_active')
    list_filter = ('category', 'gender', 'is_active')
    search_fields = ('name', 'category__name')
    list_editable = ('price', 'stock', 'is_active')
    list_per_page = 20
    inlines = [ProductSizeInline, ProductImageInline]


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'parent', 'subcategories_count')
    list_filter = ('parent',)
    search_fields = ('name', 'parent__name')

    def get_queryset(self, request):
        queryset = super().get_queryset(request)
        return queryset.annotate(_sub_count=Count('subcategories'))

    @admin.display(description='تعداد زیرشاخه')
    def subcategories_count(self, obj):
        return obj._sub_count


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ('name', 'product', 'rating', 'created', 'is_active')
    list_filter = ('is_active', 'rating', 'created')
    search_fields = ('name', 'body', 'product__name')
    actions = ['approve_comments']

    @admin.action(description='تایید نظرات انتخاب شده')
    def approve_comments(self, request, queryset):
        queryset.update(is_active=True)


@admin.register(StockNotification)
class StockNotificationAdmin(admin.ModelAdmin):
    list_display = ('size', 'phone', 'notified', 'created_at')
    list_filter = ('notified', 'created_at')
    search_fields = ('phone', 'size__product__name', 'size__name')
