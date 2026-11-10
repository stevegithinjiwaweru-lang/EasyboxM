from django.contrib import admin
from django.urls import path, include

urlpatterns = [
    path('admin/', admin.site.urls),
    path('api/auth/', include('users.api.urls')),
    path('api/vendors/', include('vendors.api.urls')),
    path('api/orders/', include('orders.api.urls')),
]
