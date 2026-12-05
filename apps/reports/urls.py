from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("combined/pdf/", views.combined_report_pdf, name="combined_report_pdf"),
    path("combined/", views.combined_report, name="combined_report"),
    path("", views.sales_reports, name="sales_reports"),
    path("table/<int:pk>/", views.table_report, name="table_report"),
]
