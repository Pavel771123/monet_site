import os
import json
import random
import requests
import time
import uuid
from django.core.files.base import ContentFile
from django.conf import settings
from .models import Article

def generate_article(topic):
    provider = getattr(settings, 'DEFAULT_AI_PROVIDER', 'gemini')
    
    article_data = None
    if provider == 'deepseek':
        try:
            article_data = _generate_with_deepseek(topic)
        except Exception as e:
            print(f"DeepSeek failed: {e}. Falling back to Gemini...")
            article_data = _generate_with_gemini(topic)
    else:
        try:
            article_data = _generate_with_gemini(topic)
        except Exception as e:
            print(f"Gemini failed: {e}. Falling back to DeepSeek...")
            article_data = _generate_with_deepseek(topic)

    # Now generate image if article generation succeeded
    if article_data:
        try:
            image_info = _generate_krea_image(topic)
            if image_info:
                article_data['image_url'] = image_info['url']
                article_data['image_alt'] = f"Изображение на тему: {topic}"
        except Exception as e:
            print(f"Krea.ai image generation failed: {e}")
            article_data['image_url'] = None
            article_data['image_alt'] = ""
            
    return article_data

def _generate_with_deepseek(topic):
    api_key = getattr(settings, 'DEEPSEEK_API_KEY', None)
    if not api_key:
        raise Exception("DEEPSEEK_API_KEY is not configured.")

    url = "https://api.deepseek.com/v1/chat/completions"
    
    prompt = f"""
    Write a complete SEO-optimized article in Russian on the topic: "{topic}".
    You must return a JSON object with the following structure:
    {{
        "title": "SEO title",
        "description": "Meta description",
        "h1": "Main heading",
        "content": "HTML content (only <h2>, <p>, <ul>, <li>, etc. No <h1>)",
        "keywords": ["keyword1", "keyword2"]
    }}
    Ensure the output is valid JSON and only JSON.
    """

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "You are a helpful SEO content generator. You output ONLY valid JSON."},
            {"role": "user", "content": prompt}
        ],
        "response_format": {"type": "json_object"},
        "temperature": 0.7
    }
    
    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}'
    }

    response = requests.post(url, headers=headers, json=payload, timeout=60)
    response.raise_for_status()
    
    data = response.json()
    content = data['choices'][0]['message']['content']
    
    parsed_data = json.loads(content.strip())
    return _add_internal_links(parsed_data)

def _generate_with_gemini(topic):
    api_key = getattr(settings, 'GEMINI_API_KEY', None)
    if not api_key:
        raise Exception("GEMINI_API_KEY is not configured.")

    models = getattr(settings, 'GEMINI_MODELS', ["gemini-2.5-flash"])
    max_retries = 3
    
    prompt = f"""
    Write a complete SEO-optimized article in Russian on the topic: "{topic}".
    Return a JSON object:
    {{
        "title": "title",
        "description": "meta",
        "h1": "h1",
        "content": "html content",
        "keywords": ["kw"]
    }}
    """

    payload = {
        "contents": [{"parts": [{"text": prompt}]}]
    }
    headers = {'Content-Type': 'application/json'}

    for model in models:
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={api_key}"
        for attempt in range(max_retries):
            try:
                resp = requests.post(url, headers=headers, json=payload, timeout=60)
                if resp.status_code == 503:
                    time.sleep(2 ** attempt)
                    continue
                resp.raise_for_status()
                raw_text = resp.json()['candidates'][0]['content']['parts'][0]['text'].strip()
                
                # Clean markdown if present
                if "```" in raw_text:
                    raw_text = raw_text.split("```")[1]
                    if raw_text.startswith("json"):
                        raw_text = raw_text[4:]
                
                parsed_data = json.loads(raw_text.strip())
                return _add_internal_links(parsed_data)
            except Exception as e:
                print(f"Gemini attempt {attempt+1} with model {model} failed: {e}")
                if attempt == max_retries - 1:
                    break
                time.sleep(1)
    
    raise Exception("Gemini generation failed after all attempts.")

def _generate_krea_image(topic):
    api_key = getattr(settings, 'KREA_API_KEY', None)
    if not api_key:
        print("KREA_API_KEY is not configured.")
        return None

    # Using the flux model as per docs
    url = "https://api.krea.ai/generate/image/bfl/flux-1-dev"
    headers = {
        'Authorization': f'Bearer {api_key}',
        'Content-Type': 'application/json'
    }
    payload = {
        "prompt": f"Professional photography of {topic}, high quality, cinematic lighting, 4k",
        "width": 1024,
        "height": 768
    }

    try:
        # Step 1: Create Job
        response = requests.post(url, headers=headers, json=payload, timeout=60)
        response.raise_for_status()
        job_data = response.json()
        job_id = job_data.get('job_id')
        
        if not job_id:
            print("Failed to get job_id from Krea.ai")
            return None

        # Step 2: Poll for results
        status_url = f"https://api.krea.ai/jobs/{job_id}"
        max_polls = 10
        for i in range(max_polls):
            time.sleep(5)
            status_resp = requests.get(status_url, headers=headers, timeout=30)
            status_resp.raise_for_status()
            res = status_resp.json()
            
            if res.get('status') == 'completed':
                # The result contains a dictionary with 'urls' key
                result_data = res.get('result', {})
                if isinstance(result_data, dict):
                    urls = result_data.get('urls', [])
                    if urls:
                        return {"url": urls[0]}
                return None
            elif res.get('status') == 'failed':
                print(f"Krea.ai job failed: {res.get('error')}")
                return None
        
        print("Krea.ai job timed out.")
        return None
    except Exception as e:
        print(f"Error calling Krea.ai: {e}")
        return None

def download_image_to_article(article, image_url):
    """Download image from URL and save it to the article's image field."""
    if not image_url:
        return
    try:
        response = requests.get(image_url, timeout=30)
        response.raise_for_status()
        
        filename = f"{uuid.uuid4()}.png"
        article.image.save(filename, ContentFile(response.content), save=True)
    except Exception as e:
        print(f"Failed to download image: {e}")

def _add_internal_links(parsed_data):
    existing_articles = list(Article.objects.filter(is_published=True))
    if existing_articles:
        target = random.choice(existing_articles)
        link_html = f'\n<br><hr>\n<p><strong>Читайте также:</strong> <a href="/{target.slug}/">{target.title}</a></p>'
        parsed_data['content'] += link_html
    return parsed_data
