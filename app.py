import sys
import threading
import time
import random
import logging
from datetime import datetime

from flask import Flask, render_template, request
from flask_socketio import SocketIO, emit, join_room, leave_room

# Ngrok entegrasyonu için (Eğer kütüphane yoksa hata vermesin diye try-except içine aldık)
try:
    from pyngrok import ngrok
except ImportError:
    ngrok = None

# Proje modüllerini import et
import config
import game_state
import auth
import game_logic
import ai_commentator

# --- LOGGING AYARLARI ---
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')

# --- FLASK VE SOCKETIO KURULUMU ---
app = Flask(__name__)
app.config['SECRET_KEY'] = 'cok_oyunculu_yilan_webrtc_anahtari'
socketio = SocketIO(app, async_mode='threading', cors_allowed_origins="*")

# --- LOBİYE KAYIT YARDIMCISI ---
def _register_user_in_lobby(sid, name, coins, inventory, selected_skin, profile_img_url): 
    """
    Kullanıcıyı (giriş/kayıt sonrası) lobiye ve oyun sistemine kaydeder.
    """
    chat_history_snapshot = []
    with game_state.game_lock:
        game_state.lobby_users[sid] = {
            'name': name,
            'is_in_voice': False,
            'coins': coins, 
            'inventory': inventory,
            'selected_skin': selected_skin,
            'profile_img': profile_img_url
        }
        logging.info(f"Kullanıcı lobiye katıldı: {name} (SID: {sid}), Coins: {coins}, Skin: {selected_skin}")
        chat_history_snapshot = game_state.game_state['chat_messages'][:] 
    
    emit('chat_history', chat_history_snapshot, to=sid)
    emit('auth_success', {
        'name': name, 
        'coins': coins, 
        'inventory': inventory, 
        'selected_skin': selected_skin,
        'profile_img': profile_img_url
    }, to=sid) 
    broadcast_lobby_update() 

# --- LOBİ GÜNCELLEME YARDIMCISI ---
def broadcast_lobby_update():
    """
    Lobideki herkesi (oyuncular ve izleyiciler) yayınlar.
    """
    lobby_list = []
    with game_state.game_lock:
        for sid, user_data in game_state.lobby_users.items():
            name = user_data.get('name', f'Bilinmeyen_{sid[:4]}')
            is_playing = sid in game_state.game_state['players']
            is_in_voice = user_data.get('is_in_voice', False)
            selected_skin_key = user_data.get('selected_skin', config.DEFAULT_INVENTORY[0])
            
            # Yılan rengi için seçili derinin rengini kullan
            color = config.SHOP_SKINS.get(selected_skin_key, {}).get('color', config.DEFAULT_SKIN_COLOR)

            # Eğer oyuncu oyundaysa, yılan rengini seçili derinin rengi olarak belirle
            if is_playing:
                 game_state.game_state['players'][sid]['color'] = color
            
            lobby_list.append({ 
                'name': name, 
                'is_playing': is_playing,
                'is_in_voice': is_in_voice,
                'color': color
            })
            
    lobby_list.sort(key=lambda x: x['name'].lower())
    socketio.emit('lobby_update', lobby_list)

# --- ANA OYUN DÖNGÜSÜ ---
def game_loop_thread():
    """
    Arka planda oyunu sürekli güncelleyen ve
    WebSocket yayını yapan thread.
    """
    logging.info("Oyun döngüsü başlatılıyor...")
    
    while True:
        try:
            emissions_to_send = []
            lobby_needs_update = False
            current_game_state_snapshot = {}
            current_speed = config.INITIAL_SPEED 
            
            with game_state.game_lock:
                emissions_to_send, lobby_needs_update = game_logic.update_game_state()
                
                if not game_state.game_state['players']:
                    game_state.game_state['speed'] = config.INITIAL_SPEED
                else:
                    max_score = 0
                    try:
                        player_list = list(game_state.game_state['players'].values())
                        if player_list:
                            max_score = max(p.get('score', 0) for p in player_list)
                    except Exception as e: 
                        logging.warning(f"Hız hesaplanırken hata oluştu: {e}")
                        max_score = 0 
                    
                    new_speed = config.INITIAL_SPEED - (max_score / 10) * config.SPEED_INCREMENT
                    game_state.game_state['speed'] = max(config.MIN_SPEED, min(config.INITIAL_SPEED, new_speed))
                
                # Hızlandırma (Boost) kontrolü
                current_time = time.time()
                boost_end_time = game_state.game_state.get('boost_active_until', 0.0)
                
                if current_time < boost_end_time:
                    game_state.game_state['speed'] *= config.BOOST_SPEED_MULTIPLIER
                    game_state.game_state['speed'] = max(config.MIN_SPEED, game_state.game_state['speed'])
                elif boost_end_time != 0.0:
                    game_state.game_state['boost_active_until'] = 0.0
                    logging.info("Hızlanma (Boost) sona erdi.")
                
                game_state.game_state['game_started'] = game_state.game_started
                current_speed = game_state.game_state.get('speed', config.INITIAL_SPEED) 
                current_game_state_snapshot = game_state.game_state.copy()
            
            # --- KİLİT ARTIK SERBEST ---
            
            for em in emissions_to_send:
                socketio.emit(em['event'], em['data'], to=em['to'])
                
            if lobby_needs_update:
                broadcast_lobby_update() 
                
            socketio.emit('game_state', current_game_state_snapshot)
            socketio.sleep(current_speed) 
                
        except Exception as e:
            logging.error(f"Oyun döngüsü hatası: {e}", exc_info=True)
            socketio.sleep(1) 

# --- FLASK ROUTE ---
@app.route('/')
def index():
    return render_template('index.html')

# --- SOCKETIO OLAYLARI (AUTH & BAĞLANTI) ---
@socketio.on('connect')
def handle_connect():
    logging.info(f"Bir kullanıcı bağlandı, giriş bekleniyor... (SID: {request.sid})")

@socketio.on('register')
def handle_register(data):
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        emit('auth_error', {'message': 'Kullanıcı adı ve şifre boş olamaz.'}, to=request.sid)
        return

    success, message, coins, inventory, selected_skin, profile_img_url = auth.register_user(username, password)
    
    if success:
        _register_user_in_lobby(request.sid, username, coins, inventory, selected_skin, profile_img_url)
    else:
        emit('auth_error', {'message': message}, to=request.sid)

@socketio.on('login')
def handle_login(data):
    username = data.get('username', '').strip()
    password = data.get('password', '').strip()

    if not username or not password:
        emit('auth_error', {'message': 'Kullanıcı adı ve şifre boş olamaz.'}, to=request.sid)
        return

    success, message, coins, inventory, selected_skin, profile_img_url = auth.login_user(username, password)

    if success:
        _register_user_in_lobby(request.sid, username, coins, inventory, selected_skin, profile_img_url)
    else:
        emit('auth_error', {'message': message}, to=request.sid)

@socketio.on('disconnect')
def handle_disconnect():
    _handle_user_leave_full(request.sid)

# --- SOCKETIO OLAYLARI (OYUN) ---
@socketio.on('join_game')
def handle_join_game():
    sid = request.sid
    with game_state.game_lock:
        if sid not in game_state.lobby_users:
            emit('force_kick', {'message': 'Lobiye kayıtlı değilsiniz. Sayfayı yenileyin.'}, to=sid)
            return
            
        name = game_state.lobby_users.get(sid, {}).get('name', f'Oyuncu_{sid[:4]}')
        selected_skin_key = game_state.lobby_users.get(sid, {}).get('selected_skin', config.DEFAULT_INVENTORY[0])
        color = config.SHOP_SKINS.get(selected_skin_key, {}).get('color', config.DEFAULT_SKIN_COLOR)

        if sid in game_state.game_state['snakes']:
            return

        all_snake_bodies = game_logic.get_all_snake_bodies(game_state.game_state['snakes'])
        empty_spots = game_logic.get_empty_spots(all_snake_bodies)
        
        if not empty_spots:
            emit('game_full', {'message': 'Oyun alanı dolu! Lütfen bekleyin.'}, to=sid)
            return

        spawn_pos = random.choice(empty_spots)
        spawn_x, spawn_y = spawn_pos
        
        new_snake = {
            'body': [{'x': spawn_x, 'y': spawn_y}],
            'direction': random.choice(['up', 'down', 'left', 'right']),
            'color': color,
            'is_alive': True 
        }
        
        new_player = { 'name': name, 'score': 0, 'color': color }
        
        game_state.game_state['snakes'][sid] = new_snake
        game_state.game_state['players'][sid] = new_player
        
        logging.info(f"Oyuncu {name} (SID: {sid}) OYUNA katıldı. Toplam oyuncu: {len(game_state.game_state['players'])}")

        emit('assign_player', {'player_id': sid}, to=sid)
        game_state.game_started = True
    
    broadcast_lobby_update() 

@socketio.on('leave_game')
def handle_leave_game():
    sid = request.sid
    removed = False
    with game_state.game_lock:
        removed = game_logic.remove_player_from_game(sid)
    if removed:
        emit('now_spectator', to=sid) 
        broadcast_lobby_update() 

@socketio.on('send_message')
def handle_send_message(data):
    sid = request.sid
    message_text = data.get('message', '').strip()
    
    chat_data = None
    with game_state.game_lock:
        if not message_text or sid not in game_state.lobby_users:
            return 

        user_data = game_state.lobby_users.get(sid, {})
        name = user_data.get('name', f"Bilinmeyen_{sid[:4]}")
        is_in_voice = user_data.get('is_in_voice', False)
        color = config.SHOP_SKINS.get(user_data.get('selected_skin', config.DEFAULT_INVENTORY[0]), {}).get('color', config.DEFAULT_SKIN_COLOR)
        
        if sid in game_state.game_state['players']:
            color = game_state.game_state['players'][sid].get('color', color)

        chat_data = {
            'name': name,
            'text': message_text, 
            'timestamp': datetime.now().strftime('%H:%M'),
            'color': color,
            'is_in_voice': is_in_voice
        }
        
        game_state.game_state['chat_messages'].append(chat_data)
        game_state.game_state['chat_messages'] = game_state.game_state['chat_messages'][-50:] 
    
    if chat_data:
        socketio.emit('new_message', chat_data) 

@socketio.on('player_move')
def handle_player_move(data):
    sid = request.sid
    new_dir = data.get('direction')
    if new_dir not in ['up', 'down', 'left', 'right']: return 
    
    try:
        with game_state.game_lock:
            if sid not in game_state.game_state['snakes']: return 
            if game_state.game_state['snakes'][sid].get('is_alive', True):
                current_dir = game_state.game_state['snakes'][sid]['direction']
                opposites = {'up': 'down', 'down': 'up', 'left': 'right', 'right': 'left'}
                if opposites.get(current_dir) != new_dir:
                     game_state.game_state['snakes'][sid]['direction'] = new_dir
    except KeyError:
        logging.warning(f"Yön değiştirme hatası: {sid} listede bulunamadı.")
    except Exception as e: 
        logging.error(f"Yön değiştirme hatası: {e}", exc_info=True)

# --- SOCKETIO OLAYLARI (WEBRTC SİNYALLEŞMESİ) ---
@socketio.on('join_room')
def handle_join_room_webrtc(data):
    room = data.get('room', 'default_webrtc_room')
    sid = request.sid
    join_room(room)
    
    other_users_snapshot = []
    username = sid
    
    with game_state.game_lock:
        if room not in game_state.webrtc_rooms:
            game_state.webrtc_rooms[room] = []
        other_users_snapshot = game_state.webrtc_rooms[room][:] 
        
        game_state.webrtc_rooms[room].append(sid)
        
        if sid in game_state.lobby_users:
            game_state.lobby_users[sid]['is_in_voice'] = True
            username = game_state.lobby_users[sid].get('name', sid)
            
    emit('other_users', {'users': other_users_snapshot}, to=sid)
    emit('user_joined', {'sid': sid}, room=room, broadcast=True, include_self=False)
    logging.info(f"Kullanıcı {username} WebRTC (Ses) odasına katıldı: {room}.")
    broadcast_lobby_update()

@socketio.on('leave_room')
def handle_leave_room_webrtc():
    _handle_user_leave_webrtc(request.sid)

@socketio.on('offer')
def handle_offer(data):
    target_sid = data.get('target')
    if target_sid:
        emit('offer', {'from': request.sid, 'offer': data.get('offer')}, room=target_sid)

@socketio.on('answer')
def handle_answer(data):
    target_sid = data.get('target')
    if target_sid:
        emit('answer', {'from': request.sid, 'answer': data.get('answer')}, room=target_sid)

@socketio.on('ice_candidate')
def handle_ice_candidate(data):
    target_sid = data.get('target')
    if target_sid:
        emit('ice_candidate', {'from': request.sid, 'candidate': data.get('candidate')}, room=target_sid)

# --- AYRILMA MANTIĞI ---
def _handle_user_leave_webrtc(sid):
    found_room = None
    lobby_changed = False
    with game_state.game_lock:
        for room_name, users in game_state.webrtc_rooms.items():
            if sid in users:
                users.remove(sid)
                found_room = room_name
                leave_room(room_name) 
                logging.info(f"Kullanıcı {sid} WebRTC odasından kaldırıldı: {room_name}.")
                break
        if sid in game_state.lobby_users:
            if game_state.lobby_users[sid].get('is_in_voice', False) == True:
                game_state.lobby_users[sid]['is_in_voice'] = False
                lobby_changed = True
    if found_room:
        emit('user_left', {'sid': sid}, room=found_room, broadcast=True)
    if lobby_changed:
        broadcast_lobby_update() 

def _handle_user_leave_full(sid):
    found_room = None
    lobby_was_changed = False
    username = sid
    with game_state.game_lock:
        username = game_state.lobby_users.get(sid, {}).get('name', sid)
        logging.info(f'Kullanıcı ayrılıyor/bağlantı koptu: {username} (SID: {sid})')
        
        for room_name, users in game_state.webrtc_rooms.items():
            if sid in users:
                users.remove(sid)
                found_room = room_name
                leave_room(room_name)
                logging.info(f"Kullanıcı {username} WebRTC odasından kaldırıldı: {room_name}.")
                break
        
        if sid in game_state.lobby_users:
            del game_state.lobby_users[sid]
            lobby_was_changed = True
            logging.info(f"Kullanıcı {username} lobiden kaldırıldı.")

        if game_logic.remove_player_from_game(sid):
             lobby_was_changed = True
    
    if found_room:
        emit('user_left', {'sid': sid}, room=found_room, broadcast=True)
    if lobby_was_changed:
        broadcast_lobby_update()

# --- SOCKETIO OLAYLARI (MAĞAZA VE ENVANTER) ---
@socketio.on('get_shop_data')
def handle_get_shop_data():
    emit('shop_data', config.SHOP_SKINS, to=request.sid)

@socketio.on('buy_item')
def handle_buy_item(data):
    sid = request.sid
    item_key = data.get('item_key')
    
    with game_state.game_lock:
        if sid not in game_state.lobby_users:
            emit('purchase_result', {'success': False, 'message': 'Lobiye kayıtlı değilsiniz.'}, to=sid)
            return
            
        user_data = game_state.lobby_users[sid]
        username = user_data['name']
        current_coins = user_data['coins']
        current_inventory = user_data['inventory']
        
        if item_key not in config.SHOP_SKINS:
            emit('purchase_result', {'success': False, 'message': 'Geçersiz öğe.'}, to=sid)
            return
            
        item = config.SHOP_SKINS[item_key]
        price = item['price']
        
        if item_key in current_inventory:
            emit('purchase_result', {'success': False, 'message': 'Bu öğe zaten envanterinizde.'}, to=sid)
            return

        if current_coins < price:
            emit('purchase_result', {'success': False, 'message': f'Yeterli coin yok. {price - current_coins} coin daha lazım.'}, to=sid)
            return
            
        new_data = auth.update_user_data(
            username, 
            coin_change=-price, 
            new_skin_to_add=item_key,
            new_selected_skin=None 
        )
        
        if new_data:
            new_coins, new_inventory, new_selected_skin, _ = new_data
            user_data['coins'] = new_coins
            user_data['inventory'] = new_inventory
            logging.info(f"Kullanıcı {username} {item_key} derisini başarıyla satın aldı. Yeni coin: {new_coins}")
            emit('purchase_result', {
                'success': True, 
                'message': f'"{item_key}" derisi başarıyla satın alındı!',
                'coins': new_coins,
                'inventory': new_inventory
            }, to=sid)
        else:
            emit('purchase_result', {'success': False, 'message': 'Sunucu hatası. Satın alma tamamlanamadı.'}, to=sid)

@socketio.on('select_skin')
def handle_select_skin(data):
    sid = request.sid
    skin_key = data.get('skin_key')
    
    with game_state.game_lock:
        if sid not in game_state.lobby_users:
            emit('skin_selection_result', {'success': False, 'message': 'Lobiye kayıtlı değilsiniz.'}, to=sid)
            return
            
        user_data = game_state.lobby_users[sid]
        username = user_data['name']
        current_inventory = user_data['inventory']
        
        if skin_key not in config.SHOP_SKINS or skin_key not in current_inventory:
            emit('skin_selection_result', {'success': False, 'message': 'Geçersiz veya sahip olunmayan deri seçimi.'}, to=sid)
            return
            
        if user_data['selected_skin'] == skin_key:
             emit('skin_selection_result', {'success': True, 'message': f'"{skin_key}" zaten seçili!'}, to=sid)
             return

        new_data = auth.update_user_data(
            username, 
            coin_change=0, 
            new_skin_to_add=None, 
            new_selected_skin=skin_key 
        )
        
        if new_data:
            new_selected_skin = new_data[2]
            user_data['selected_skin'] = new_selected_skin
            logging.info(f"Kullanıcı {username} {skin_key} derisini seçti.")
            emit('skin_selection_result', {
                'success': True, 
                'message': f'"{skin_key}" derisi seçildi!',
                'selected_skin': new_selected_skin
            }, to=sid)
            broadcast_lobby_update()
        else:
            emit('skin_selection_result', {'success': False, 'message': 'Sunucu hatası. Seçim tamamlanamadı.'}, to=sid)

@socketio.on('update_profile')
def handle_update_profile(data):
    sid = request.sid
    new_password = data.get('new_password', '').strip()
    new_img_url = data.get('new_img_url', '').strip()

    with game_state.game_lock:
        if sid not in game_state.lobby_users:
            emit('profile_update_result', {'success': False, 'message': 'Lobiye kayıtlı değilsiniz.'}, to=sid)
            return
        
        user_data = game_state.lobby_users[sid]
        username = user_data['name']
        
        new_data = auth.update_user_data(
            username,
            new_password=new_password or None, 
            new_profile_img_url=new_img_url or None 
        )
        
        if new_data:
            _, _, _, new_profile_img_url = new_data
            user_data['profile_img'] = new_profile_img_url
            logging.info(f"Kullanıcı {username} profilini güncelledi.")
            emit('profile_update_result', {
                'success': True, 
                'message': 'Profil başarıyla güncellendi!',
                'new_profile_img': new_profile_img_url
            }, to=sid)
        else:
            emit('profile_update_result', {'success': False, 'message': 'Sunucu hatası. Profil güncellenemedi.'}, to=sid)

# --- SUNUCU BAŞLANGICI ---
if __name__ == '__main__':
    auth.setup_users_file() 
    ai_commentator.setup_gemini()
    
    with game_state.game_lock:
        game_logic.spawn_food()

    # --- NGROK ENTEGRASYONU (OTOMATİK LİNK OLUŞTURMA) ---
    if ngrok:
        try:
            # Varsa eski tünelleri temizle
            ngrok.kill()
            
            # 5000 Portunu aç
            # NOT: Eğer 'ngrok config add-authtoken <TOKEN>' yapmadıysan 
            # burası hata verebilir veya geçici oturum açabilir.
            public_url = ngrok.connect(5000).public_url
            
            print("\n" + "="*60)
            print(f" >>> OYUN LINKI (Arkadaşlarına bunu at): {public_url} <<<")
            print("="*60 + "\n")
            
            logging.info(f"Ngrok Tüneli Başlatıldı: {public_url}")
        except Exception as e:
            logging.error(f"Ngrok otomatik başlatılamadı (Manuel başlatmayı deneyebilirsin): {e}")
            print("Ngrok hatası: ", e)
    else:
        logging.warning("pyngrok kütüphanesi bulunamadı. Sadece yerel ağda (localhost) çalışacak.")
        logging.warning("Yüklemek için: pip install pyngrok")

    # Ana oyun döngüsünü başlat
    game_thread = threading.Thread(target=game_loop_thread, daemon=True)
    game_thread.start()
    
    # Gemini Spiker thread'ini başlat
    if ai_commentator.gemini_model: 
        commentator_thread = threading.Thread(target=ai_commentator.gemini_commentator_thread, args=(socketio,), daemon=True)
        commentator_thread.start()
    
    logging.info(f"Yılan Oyunu Sunucusu http://0.0.0.0:5000 adresinde başlatılıyor...")
    socketio.run(app, host='0.0.0.0', port=5000, debug=True, allow_unsafe_werkzeug=True)