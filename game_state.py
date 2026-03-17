import threading
import config

# --- PAYLAŞILAN KİLİTLER ---
game_lock = threading.RLock()       # Ana oyun durumu, lobi ve webrtc odaları için
users_file_lock = threading.Lock()  # users.txt dosyasına erişim için

# --- PAYLAŞILAN DURUM (STATE) ---\
game_state = {
    'snakes': {},       
    'players': {},      
    'food': { 'x': 15, 'y': 15 },
    'golden_food': None, # YENİ: Altın yem konumu {'x': ?, 'y': ?} veya None
    'boost_active_until': 0.0, # YENİ: Hızlanmanın bitiş zamanı (time.time() damgası)
    'board_size': {'width': config.BOARD_WIDTH, 'height': config.BOARD_HEIGHT},
    'game_started': False,
    'speed': config.INITIAL_SPEED, 
    'chat_messages': [] 
}
# YENİ: lobby_users'daki her SID için şu veriler tutulur:
# { 'name': str, 'is_in_voice': bool, 'coins': int, 'inventory': list[str], 'selected_skin': str }
webrtc_rooms = {}       
lobby_users = {}        
game_started = False