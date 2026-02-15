from django.urls import path
from . import views

urlpatterns = [
    # API endpoints
    path('api/request-code/', views.request_code, name='request_code'),
    path('api/verify-code/', views.verify_code, name='verify_code'),
    path('api/profile/', views.get_profile, name='profile'),
    path('api/activate-invite/', views.activate_invite, name='activate_invite'),
    path('api/logout/', views.logout_view, name='api_logout'),

    # Template views
    path('', views.login_page, name='login_page'),
    path('verify/', views.verify_page, name='verify_page'),
    path('profile/', views.profile_page, name='profile_page'),
]