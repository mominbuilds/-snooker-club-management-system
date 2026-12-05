from django.urls import path

from . import views

app_name = 'billing'

urlpatterns = [
    path('table/<int:pk>/', views.table_bills, name='table'),
    path('visit/<int:day_pk>/', views.visit_bills, name='visit'),
    path('visit/<int:day_pk>/make/', views.make_visit_bill, name='visit_make'),
    path('bill/<int:pk>/', views.bill_detail, name='bill'),
    path('bill/<int:pk>/pay/', views.pay, name='pay'),
    path('bill/<int:pk>/discount/', views.discount, name='discount'),
    path('pending-bills/', views.pending_bills, name='pending_bills'),
    path('history/', views.sales_history, name='history'),
    path('discounts/', views.discount_history, name='discounts'),
]

