from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path('admin/', admin.site.urls),
    path('prices/', include('apps.tables.urls')),
    path('customers/', include('apps.customers.urls')),
    path('play/', include('apps.play.urls')),
    path('billing/', include('apps.billing.urls')),
    path('reports/', include('apps.reports.urls')),
    path('', include('apps.accounts.urls')),
]
