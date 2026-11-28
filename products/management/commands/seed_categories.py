from django.core.management.base import BaseCommand
from products.models import Category


class Command(BaseCommand):
    help = 'ایجاد و به‌روزرسانی درخت دسته‌بندی‌های فروشگاه کیدو مارکت'

    def handle(self, *args, **kwargs):
        category_tree = {
            "پوشاک": [
                "بلوز و تیشرت",
                "هودی، سویشرت و بافت",
                "شلوار، لگ و سرهمی",
                "پیراهن و ست‌های راحتی / مجلسی",
                "کاپشن و پالتو",
            ],
            "جوراب و پاپوش": [
                "جوراب مچی و ساق‌کوتاه",
                "جوراب ساق‌بلند و فانتزی",
                "جوراب‌شلواری و پاپوش",
            ],
            "کیف و کوله‌پشتی": [
                "کوله‌پشتی مهد و مدرسه",
                "کیف دستی و کراس‌بادی",
                "جامدادی و کیف کوچک",
            ],
            "کلاه، شال و اکسسوری": [
                "کلاه بافتنی و شال‌گردن",
                "کلاه کپ و آفتاب‌گیر",
                "گیره، کش‌مو و اکسسوری کودک",
            ],
        }

        created_count = 0

        for parent_name, children in category_tree.items():
            parent_cat, created = Category.objects.get_or_create(
                name=parent_name,
                parent=None
            )
            if created:
                created_count += 1
                self.stdout.write(self.style.SUCCESS(f'دسته اصلی ساخته شد: {parent_name}'))

            for child_name in children:
                _, child_created = Category.objects.get_or_create(
                    name=child_name,
                    parent=parent_cat
                )
                if child_created:
                    created_count += 1
                    self.stdout.write(f'  └─ زیرشاخه اضافه شد: {child_name}')

        if created_count == 0:
            self.stdout.write(self.style.WARNING('همه دسته‌بندی‌ها از قبل وجود داشتند؛ تغییر جدیدی اعمال نشد.'))
        else:
            self.stdout.write(self.style.SUCCESS(f'عملیات با موفقیت انجام شد. تعداد {created_count} دسته‌بندی جدید اضافه شد.'))