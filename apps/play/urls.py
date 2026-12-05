from django.urls import path

from . import views

app_name = 'play'

urlpatterns = [
    path('', views.board, name='board'),
    path('quit-history/', views.quit_history, name='quit_history'),
    path('table/<int:pk>/start/', views.start, name='start'),
    path('table/<int:pk>/century/', views.century_start, name='century_start'),
    path('table/<int:pk>/hourly/', views.hourly_start, name='hourly_start'),
    path('table/<int:pk>/close/', views.close, name='close'),
    path('frame/<int:pk>/end/', views.end, name='end'),
    path('frame/<int:pk>/century-end/', views.century_end, name='century_end'),
    path('frame/<int:pk>/hourly-end/', views.hourly_end, name='hourly_end'),
    path('frame/<int:pk>/quit/', views.quit_view, name='quit'),
]

