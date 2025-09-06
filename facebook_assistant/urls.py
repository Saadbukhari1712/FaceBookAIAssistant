from django.urls import path
from . import  views
urlpatterns={
    path('',views.fetch_and_reply  ),
    path("message", views.messages ),
    path("webhook" , views.facebook_webhook),

}