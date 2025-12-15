import requests
from bs4 import BeautifulSoup

headers = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36'
}

response = requests.get('https://pikabu.ru/tag/Мемы', headers=headers)
print(f"Status: {response.status_code}")
print(f"URL: {response.url}")

soup = BeautifulSoup(response.text, 'lxml')

# Ищем по разным возможным селекторам
img_selectors = [
    'img.story-image__image',
    'img[data-img]',
    'img[src]',
    'source[data-srcset]',
    'div[data-image-url]'
]

image_links = []
for selector in img_selectors:
    images = soup.select(selector)
    print(f"\nНайдено элементов для селектора {selector}: {len(images)}")
    for i, img in enumerate(images):
        img_url = None
        
        if selector.startswith('img'):
            if img.get('data-img'):
                img_url = img['data-img']
            elif img.get('data-src'):
                img_url = img['data-src']
            elif img.get('src'):
                img_url = img['src']
        elif selector == 'source[data-srcset]':
            if img.get('data-srcset'):
                img_url = img['data-srcset'].split(',')[0].strip().split(' ')[0]
        elif selector == 'div[data-image-url]':
            img_url = img['data-image-url']
        
        if img_url:
            if '?' in img_url:
                img_url = img_url.split('?')[0]
            if '#' in img_url:
                img_url = img_url.split('#')[0]
            
            if img_url.startswith('//'):
                img_url = 'https:' + img_url
            elif img_url.startswith('/'):
                img_url = 'https://pikabu.ru' + img_url
            
            if (img_url.startswith('http') and 
                any(img_url.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp'])):
                if img_url not in image_links:
                    image_links.append(img_url)
                    print(f"  Найдено изображение {len(image_links)}: {img_url}")

print(f"\nВсего найдено уникальных изображений: {len(image_links)}")
for i, url in enumerate(image_links):
    print(f"{i+1}: {url}")