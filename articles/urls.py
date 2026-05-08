from django.urls import path
from django.contrib.auth import views as auth_views
from django.contrib.sitemaps.views import sitemap
from django.views.generic import TemplateView
from .sitemaps import ArticleSitemap
from . import views

sitemaps = {
    'articles': ArticleSitemap,
}

urlpatterns = [
    path('', views.index, name='index'),
    path('generate/', views.generate_article_view, name='generate_article'),
    path('my-articles/', views.my_articles, name='my_articles'),
    
    # Auth URLs
    path('login/', auth_views.LoginView.as_view(template_name='auth/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),
    path('register/', views.register_view, name='register'),
    
    # SEO URLs
    path('sitemap.xml', sitemap, {'sitemaps': sitemaps}, name='django.contrib.sitemaps.views.sitemap'),
    path('robots.txt', TemplateView.as_view(template_name="robots.txt", content_type="text/plain")),
    
    # Detail view (catch-all for slugs)
    path('<slug:slug>/', views.article_detail, name='article_detail'),
]
