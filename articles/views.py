from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, authenticate, logout
from django.contrib.auth.decorators import login_required, permission_required
from django.utils import timezone
from django.http import HttpResponse, Http404
from .models import Article
from .forms import GenerateArticleForm, UserRegisterForm
from .services import generate_article
import datetime

def index(request):
    articles = Article.objects.filter(is_published=True).order_by('-created_at')[:20]
    return render(request, 'articles/index.html', {'articles': articles})

@login_required
def my_articles(request):
    articles = Article.objects.filter(author=request.user).order_by('-created_at')
    return render(request, 'articles/my_articles.html', {'articles': articles})

@login_required
@permission_required('articles.add_article', raise_exception=True)
def generate_article_view(request):
    today = timezone.localdate()
    # Limit: 5 articles per day per user
    daily_count = Article.objects.filter(
        author=request.user,
        created_at__date=today
    ).count()
    
    limit_reached = daily_count >= 5
    error_message = None

    if request.method == 'POST':
        form = GenerateArticleForm(request.POST)
        if form.is_valid() and not limit_reached:
            topic = form.cleaned_data['topic']
            try:
                ai_data = generate_article(topic)
                # Create the article
                article = Article.objects.create(
                    title=ai_data.get('title', topic),
                    content=ai_data.get('content', ''),
                    description=ai_data.get('description', ''),
                    keywords=ai_data.get('keywords', []),
                    image_alt=ai_data.get('image_alt', ''),
                    author=request.user,
                    is_published=True,
                )
                
                # Download the image if available
                from .services import download_image_to_article
                image_url = ai_data.get('image_url')
                if image_url:
                    download_image_to_article(article, image_url)

                return redirect('article_detail', slug=article.slug)
            except Exception as e:
                error_message = f"Ошибка генерации: {str(e)}"
    else:
        form = GenerateArticleForm()

    return render(request, 'articles/generate.html', {
        'form': form,
        'daily_count': daily_count,
        'limit_reached': limit_reached,
        'error_message': error_message
    })

def article_detail(request, slug):
    article = get_object_or_404(Article, slug=slug, is_published=True)
    return render(request, 'articles/detail.html', {'article': article})

def register_view(request):
    if request.method == 'POST':
        form = UserRegisterForm(request.POST)
        if form.is_valid():
            user = form.save(commit=False)
            user.set_password(form.cleaned_data['password'])
            user.save()
            login(request, user)
            return redirect('index')
    else:
        form = UserRegisterForm()
    return render(request, 'auth/register.html', {'form': form})
