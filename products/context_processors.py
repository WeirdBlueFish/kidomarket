from .models import Category


def categories_context(request):
    """
    ارسال دسته‌بندی‌های اصلی فعال همراه با زیرشاخه‌ها به کانتکست تمام تمپلیت‌ها
    """
    categories = (
        Category.objects.filter(parent=None)
        .prefetch_related('subcategories')
        .order_by('id')
    )
    return {
        'categories': categories,
    }