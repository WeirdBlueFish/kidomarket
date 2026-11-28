from django.urls import path
from . import views

app_name = 'support'

urlpatterns = [
    path('send/', views.send_message_view, name='send_message'),
    path('messages/', views.get_messages_view, name='get_messages'),
    path('webhook/', views.telegram_webhook, name='telegram_webhook'),
]