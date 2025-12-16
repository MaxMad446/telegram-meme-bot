import os
import telebot
import requests
from bs4 import BeautifulSoup
import random
import time
import logging
from typing import List, Optional

# Настройка логирования
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

# Инициализация бота с токеном
TOKEN = os.getenv('TELEGRAM_BOT_TOKEN', 'YOUR_BOT_TOKEN')
bot = telebot.TeleBot(TOKEN, parse_mode='HTML')

# Команда /start
@bot.message_handler(commands=['start'])
def start(message):
    bot.reply_to(message, "Привет! Я бот для мемов. Нажми /meme, чтобы получить мем!\n\nДоступные команды: \n/meme - получить мем\n/clear - очистить историю мемов\n/stats - посмотреть статистику\n/help - помощь")

# Глобальный кэш для отслеживания уже отправленных мемов
sent_memes_cache = {}

# Максимальный размер кэша на пользователя
MAX_CACHE_SIZE = 50

# Команда /meme
@bot.message_handler(commands=['meme'])
def send_meme(message):
    """Отправляет случайный мем с Pikabu.ru, избегая повторений."""
    user_id = message.from_user.id
    logger.info(f"Получена команда /meme от пользователя {user_id}")
    
    # Инициализация кэша для пользователя
    if user_id not in sent_memes_cache:
        sent_memes_cache[user_id] = []
    
    # Получаем новый мем
    meme_url = get_meme_from_pikabu()
    
    if meme_url:
        # Проверяем, не отправляли ли мы уже этот мем пользователю
        max_attempts = 3
        attempt = 0
        
        while meme_url in sent_memes_cache[user_id] and attempt < max_attempts:
            logger.info(f"Мем уже отправлялся пользователю {user_id}, поиск альтернативы...")
            meme_url = get_meme_from_pikabu()
            attempt += 1
        
        try:
            bot.send_photo(
                message.chat.id, 
                meme_url,
                caption="\U0001F923 Мем с Pikabu.ru"
            )
            logger.info(f"Мем отправлен: {meme_url}")
            
            # Добавляем мем в кэш пользователя
            sent_memes_cache[user_id].append(meme_url)
            
            # Ограничиваем размер кэша
            if len(sent_memes_cache[user_id]) > MAX_CACHE_SIZE:
                sent_memes_cache[user_id] = sent_memes_cache[user_id][-MAX_CACHE_SIZE:]
                
            # Обновляем статистику
            bot_stats['total_memes_sent'] += 1
            command_name = 'meme'
            bot_stats['commands_used'][command_name] = bot_stats['commands_used'].get(command_name, 0) + 1
            
        except Exception as e:
            logger.error(f"Ошибка при отправке мема: {e}")
            bot.reply_to(message, "\u274C Не удалось отправить мем. Попробуйте позже.")
    else:
        bot.reply_to(message, "\u274C Не удалось найти мемы на Пикабу. Попробуйте позже.")
        logger.warning("Мемы не найдены на Pikabu")

def get_meme_from_pikabu() -> Optional[str]:
    """Получает случайный URL мема с Pikabu.ru.
    
    Returns:
        URL мема или None, если не удалось получить
    """
    headers = {
        'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36',
        'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
        'Accept-Language': 'ru-RU,ru;q=0.8,en-US;q=0.5,en;q=0.3',
        'Accept-Encoding': 'gzip, deflate',
        'Connection': 'keep-alive',
        'Upgrade-Insecure-Requests': '1',
    }
    
    try:
        logger.info("Попытка получить мемы с Pikabu.ru")
        response = requests.get(
            'https://pikabu.ru/tag/Мемы', 
            headers=headers, 
            timeout=15,
            allow_redirects=True,
            verify=True
        )
        
        response.raise_for_status()
        
        # Добавляем проверку кодировки
        if response.encoding == 'ISO-8859-1':
            response.encoding = response.apparent_encoding
            
        soup = BeautifulSoup(response.text, 'lxml')
        
        # Находим все возможные элементы с изображениями
        image_links = []
        
        # Ищем по разным возможным селекторам изображений
        img_selectors = [
            'img.story-image__image',  # Основные изображения статей
            'img[data-img]',           # Изображения, загружаемые динамически
            'img[data-src]',           # Отложенно загружаемые изображения
            'img[src]',                # Все изображения с src атрибутом
            'source[data-srcset]',      # Источники изображений для picture элементов
            'div[data-image-url]'       # Блоки с изображениями
        ]
        
        image_links = []
        seen_urls = set()  # Для отслеживания уже добавленных URL
        
        for selector in img_selectors:
            elements = soup.select(selector)
            logger.debug(f"Найдено {len(elements)} элементов по селектору {selector}")
            
            for element in elements:
                img_url = None
                
                # Извлечение URL в зависимости от типа элемента и селектора
                if selector.startswith('img'):
                    # Приоритет: data-img -> data-src -> src
                    if element.get('data-img'):
                        img_url = element['data-img']
                    elif element.get('data-src'):
                        img_url = element['data-src']
                    elif element.get('src'):
                        img_url = element['src']
                elif selector == 'source[data-srcset]':
                    if element.get('data-srcset'):
                        # Извлекаем первый URL из srcset
                        img_url = element['data-srcset'].split(',')[0].strip().split(' ')[0]
                elif selector == 'div[data-image-url]':
                    img_url = element['data-image-url']
                
                if img_url:
                    # Очистка URL от параметров и якорей
                    if '?' in img_url:
                        img_url = img_url.split('?')[0]
                    if '#' in img_url:
                        img_url = img_url.split('#')[0]
                    
                    # Преобразование относительных URL в абсолютные
                    if img_url.startswith('//'):
                        img_url = 'https:' + img_url
                    elif img_url.startswith('/'):
                        img_url = 'https://pikabu.ru' + img_url
                    
                    # Валидация и фильтрация изображений
                    if (img_url.startswith('http') and 
                        any(img_url.lower().endswith(ext) for ext in ['.jpg', '.jpeg', '.png', '.gif', '.webp']) and
                        img_url not in seen_urls and
                        'avatar' not in img_url.lower() and  # Исключаем аватарки пользователей
                        'community' not in img_url.lower()): # Исключаем иконки сообществ
                        
                        image_links.append(img_url)
                        seen_urls.add(img_url)
                        logger.debug(f"Добавлено изображение: {img_url}")
        
        logger.info(f"Всего найдено уникальных мемов: {len(image_links)}")
        
        if image_links:
            return random.choice(image_links)
        else:
            logger.warning("Мемы не найдены на Pikabu после анализа всех селекторов")
            return None
    
    except requests.exceptions.RequestException as e:
        logger.error(f"Ошибка запроса к Pikabu: {e}")
    except Exception as e:
        logger.error(f"Неожиданная ошибка при парсинге Pikabu: {e}")
    
    return None

# Команда /clear
@bot.message_handler(commands=['clear'])
def clear_cache(message):
    """Очищает историю мемов для пользователя."""
    user_id = message.from_user.id
    logger.info(f"Получена команда /clear от пользователя {user_id}")
    
    if user_id in sent_memes_cache:
        count = len(sent_memes_cache[user_id])
        del sent_memes_cache[user_id]
        bot.reply_to(message, f"\U0001F4D1 История мемов очищена! Удалено {count} мемов из истории.")
        logger.info(f"Очищена история мемов для пользователя {user_id}, удалено {count} мемов")
        
        # Обновляем статистику
        command_name = 'clear'
        bot_stats['commands_used'][command_name] = bot_stats['commands_used'].get(command_name, 0) + 1
        
    else:
        bot.reply_to(message, "\U0001F4D1 История мемов и так пуста!")
        logger.info(f"История мемов для пользователя {user_id} уже была пуста")
        
        # Обновляем статистику
        command_name = 'clear'
        bot_stats['commands_used'][command_name] = bot_stats['commands_used'].get(command_name, 0) + 1

# Глобальные статистики
bot_stats = {
    'total_memes_sent': 0,
    'total_users': set(),
    'commands_used': {}
}

# Команда /stats
@bot.message_handler(commands=['stats'])
def show_stats(message):
    """Показывает статистику использования бота."""
    user_id = message.from_user.id
    logger.info(f"Получена команда /stats от пользователя {user_id}")
    
    # Обновляем статистику пользователей
    bot_stats['total_users'].add(user_id)
    
    # Считаем статистику по командам
    total_commands = sum(bot_stats['commands_used'].values())
    
    stats_message = f"\U0001F4CA Статистика бота:\n\n"
    stats_message += f"Всего отправлено мемов: {bot_stats['total_memes_sent']}\n"
    stats_message += f"Уникальных пользователей: {len(bot_stats['total_users'])}\n"
    stats_message += f"Всего команд обработано: {total_commands}\n\n"
    
    if total_commands > 0:
        stats_message += "Статистика по командам:\n"
        for command, count in bot_stats['commands_used'].items():
            percentage = (count / total_commands) * 100
            stats_message += f"/{command}: {count} ({percentage:.1f}%)\n"
    
    bot.reply_to(message, stats_message)
    logger.info(f"Отправлена статистика пользователю {user_id}")

# Команда /help
@bot.message_handler(commands=['help'])
def help_command(message):
    """Показывает помощь по использованию бота."""
    user_id = message.from_user.id
    logger.info(f"Получена команда /help от пользователя {user_id}")
    
    help_text = "\U00002753 Помощь по боту:\n\n"
    help_text += "/start - начать работу с ботом\n"
    help_text += "/meme - получить случайный мем\n"
    help_text += "/clear - очистить историю просмотренных мемов\n"
    help_text += "/stats - посмотреть статистику использования бота\n"
    help_text += "/help - показать это сообщение\n\n"
    help_text += "Бот получает мемы с сайта Pikabu.ru и старается не повторять уже показанные мемы.\n"
    help_text += "История мемов хранится отдельно для каждого пользователя."    
    
    bot.reply_to(message, help_text)
    logger.info(f"Отправлена помощь пользователю {user_id}")

# Запуск бота
if __name__ == '__main__':
    # Прокси отключен, так как не требуется для доступа к Pikabu
    
    bot.polling(none_stop=True)