from django.contrib import admin
from .models import UserProfile, Child


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'phone', 'address')
    search_fields = ('user__username', 'phone')


@admin.register(Child)
class ChildAdmin(admin.ModelAdmin):
    list_display = ('name', 'user', 'gender', 'birth_date', 'body_type', 'updated_at')
    list_filter = ('gender', 'body_type')
    search_fields = ('name', 'user__username')