import os

# YENİ: Dosya yolunu mutlak hale getir
# Bu, 'app.py'yi nereden çalıştırırsanız çalıştırın,
# 'users.txt' dosyasının hep bu 'config.py' dosyasının yanında olmasını sağlar.
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# --- TEMEL OYUN AYARLARI ---
BOARD_WIDTH = 30
BOARD_HEIGHT = 30
INITIAL_SPEED = 0.25      
MIN_SPEED = 0.07          
SPEED_INCREMENT = 0.005    
PLAYER_COLORS = ['#3498db', '#2ecc71', '#e74c3c', '#f1c40f', '#9b59b6', '#1abc9c', '#e67e22', '#e84393', '#d35400']

# YENİ: Altın Yem ve Hızlanma Ayarları
GOLD_FOOD_SPAWN_CHANCE = 0.15 # Normal yem yendiğinde %15 şans
BOOST_DURATION_SECONDS = 5.0  # Hızlanmanın süresi (saniye)
BOOST_SPEED_MULTIPLIER = 0.5  # Hızı bu çarpanla çarpar (örn 0.25sn -> 0.125sn)
COIN_REWARD_GOLD = 50         # Altın yem yeme ödülü

# --- GEMINI SPIKER AYARLARI ---
ENCODED_KEY = "QUl6YVN5RDRsM2ZWbUR3cWxkQkdWYjhmdVhGQk53UXExQXFveFo0" 
GEMINI_COMMENTATOR_NAME = "Gemini Sunucusu"
GEMINI_COLOR = "#9b59b6" 
GEMINI_COOLDOWN_SECONDS = 20 

# --- KULLANICI/COIN AYARLARI ---
USERS_FILE = os.path.join(BASE_DIR, 'users.txt') # YENİ: Mutlak dosya yolu
DEFAULT_STARTING_COINS = 100
COIN_REWARD_EAT = 10
COIN_PENALTY_CRASH = -10

# YENİ: MAĞAZA AYARLARI
DEFAULT_SKIN_COLOR = '#999999' # Varsayılan derinin rengi
DEFAULT_INVENTORY = ['Default'] # Yeni kullanıcıların envanteri

SHOP_SKINS = {
    'Default': {'color': DEFAULT_SKIN_COLOR, 'price': 0, 'emoji': '⚪'},
    'OceanBlue': {'color': '#0077b6', 'price': 100, 'emoji': '🟦'},
    'LavaRed': {'color': '#e63946', 'price': 150, 'emoji': '🟥'},
    'Emerald': {'color': '#00a36c', 'price': 200, 'emoji': '🟩'},
    'GoldRush': {'color': '#ffd700', 'price': 300, 'emoji': '👑'},
    'DarkViolet': {'color': '#5a189a', 'price': 250, 'emoji': '🟪'}
}