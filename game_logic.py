import random
import logging
import time # YENİ
import config
import game_state
import auth # YENİ: Coin güncellemesi için auth modülünü import et

# --- YARDIMCI FONKSİYONLAR ---

def get_empty_spots(all_snake_bodies_set):
    """Tüm yılanların kapladığı alan dışındaki boş koordinatları döndürür."""
    board_coords = set(
        (x, y) 
        for x in range(config.BOARD_WIDTH) 
        for y in range(config.BOARD_HEIGHT)
    )
    return list(board_coords - all_snake_bodies_set)

def get_all_snake_bodies(snakes_dict):
    """Oyun durumundaki tüm yılanların vücut parçalarını bir set olarak döndürür."""
    all_bodies = set()
    for sid, snake in snakes_dict.items():
        if snake.get('is_alive', True): 
            for segment in snake['body']:
                all_bodies.add((segment['x'], segment['y']))
    return all_bodies

def spawn_food():
    """
    Oyun alanında rastgele yeni bir yem oluşturur.
    DİKKAT: game_lock dışarıdan alınmış olmalı.
    """
    all_snake_bodies = get_all_snake_bodies(game_state.game_state['snakes'])
    empty_spots = get_empty_spots(all_snake_bodies)
    if not empty_spots:
        logging.warning("Tahta dolu, yeni yem oluşturulamıyor.")
        return
    food_x, food_y = random.choice(empty_spots)
    game_state.game_state['food'] = {'x': food_x, 'y': food_y}

# YENİ: Altın Yem oluşturma fonksiyonu
def spawn_golden_food():
    """
    Oyun alanında rastgele yeni bir altın yem oluşturur.
    DİKKAT: game_lock dışarıdan alınmış olmalı.
    """
    all_snake_bodies = get_all_snake_bodies(game_state.game_state['snakes'])
    
    # Normal yemin üzerine gelmesin
    try:
        food_pos = (game_state.game_state['food']['x'], game_state.game_state['food']['y'])
        all_snake_bodies.add(food_pos)
    except KeyError: pass # Normal yem yoksa (çok nadir)
        
    empty_spots = get_empty_spots(all_snake_bodies)
    if not empty_spots:
        logging.warning("Tahta dolu, altın yem oluşturulamıyor.")
        return
    gold_x, gold_y = random.choice(empty_spots)
    game_state.game_state['golden_food'] = {'x': gold_x, 'y': gold_y}
    logging.info(f"Altın Yem oluşturuldu: {gold_x}, {gold_y}")

def remove_player_from_game(sid):
    """
    Bir yılanı ve oyuncu skorunu oyundan güvenle kaldırır.
    DİKKAT: game_lock dışarıdan alınmış olmalı.
    """
    was_playing = False
    
    if sid not in game_state.game_state['snakes']:
        return False # Zaten oyunda değil
    
    del game_state.game_state['snakes'][sid]
    
    if sid in game_state.game_state['players']:
        crashed_player_name = game_state.game_state['players'][sid].get('name', 'Bilinmeyen')
        del game_state.game_state['players'][sid]
        logging.info(f"Oyuncu {crashed_player_name} (SID: {sid}) oyundan kaldırıldı (çarptı veya ayrıldı).")
        was_playing = True

    return was_playing

def handle_snake_crash(crashed_sid):
    """
    Bir yılanın çarptığını işler ve oyuncuyu oyundan atar.
    DİKKAT: game_lock dışarıdan alınmış olmalı.
    """
    return remove_player_from_game(crashed_sid)


# --- ANA OYUN DÖNGÜSÜ ---
def update_game_state():
    """
    Oyunun bir sonraki "karesini" hesaplayan ana mantık.
    DİKKAT: game_lock dışarıdan alınmış olmalı.
    Gönderilecek yayınları (emissions) ve lobi güncelleme ihtiyacını döndürür.
    """
    
    emissions_to_send = []
    lobby_needs_update = False
    
    if not game_state.game_started or not game_state.game_state['snakes']:
        game_state.game_started = False
        return emissions_to_send, lobby_needs_update

    # --- 1. Adım: Tüm yılanların mevcut vücutlarını haritala ---
    all_snake_bodies_map = {}
    head_map = {} 
    living_snake_sids_step1 = list(game_state.game_state['snakes'].keys()) 
    for sid in living_snake_sids_step1:
        if sid in game_state.game_state['snakes']: 
            snake = game_state.game_state['snakes'][sid]
            for i, segment in enumerate(snake['body']):
                pos = (segment['x'], segment['y'])
                all_snake_bodies_map[pos] = sid
                if i == 0:
                    head_map[pos] = sid

    # --- 2. Adım: Yeni kafa pozisyonlarını hesapla ---
    new_heads = {} 
    new_head_positions = {} 
    living_snake_sids = list(game_state.game_state['snakes'].keys()) 
    
    for sid in living_snake_sids:
        if sid in game_state.game_state['snakes']: 
            snake = game_state.game_state['snakes'][sid]
            head = snake['body'][0].copy()
            if snake['direction'] == 'up': head['y'] -= 1
            elif snake['direction'] == 'down': head['y'] += 1
            elif snake['direction'] == 'left': head['x'] -= 1
            elif snake['direction'] == 'right': head['x'] += 1
            
            head['x'] = head['x'] % config.BOARD_WIDTH
            head['y'] = head['y'] % config.BOARD_HEIGHT
            
            new_heads[sid] = head
            head_pos = (head['x'], head['y'])
            if head_pos not in new_head_positions:
                new_head_positions[head_pos] = []
            new_head_positions[head_pos].append(sid)

    # --- 3. Adım: Çarpışmaları tespit et ---
    crashed_sids = set()
    for sid in living_snake_sids:
        if sid not in new_heads: continue
        head = new_heads[sid]
        head_pos = (head['x'], head['y'])
        
        my_body_set = set((seg['x'], seg['y']) for seg in game_state.game_state['snakes'][sid]['body'][1:])
        if head_pos in my_body_set:
            crashed_sids.add(sid)
            continue
        
        if head_pos in all_snake_bodies_map:
            if head_pos not in head_map: 
                crashed_sids.add(sid)
                continue
        
        if len(new_head_positions[head_pos]) > 1:
            for crashed_sid in new_head_positions[head_pos]:
                crashed_sids.add(crashed_sid)

    # --- 4. Adım: Durumları Güncelle (Yeme, Büyüme ve Ölme + COINLER) ---
    food_was_eaten = False
    for sid in living_snake_sids:
        if sid in crashed_sids:
            # --- COIN CEZASI ---
            try:
                username = game_state.lobby_users.get(sid, {}).get('name')
                if username:
                    new_coins = auth.update_user_coins(username, config.COIN_PENALTY_CRASH) # auth modülünü kullan
                    if new_coins is not None:
                        emissions_to_send.append({
                            'event': 'update_coins',
                            'data': {'coins': new_coins},
                            'to': sid
                        })
            except Exception as e:
                logging.error(f"Coin cezası verilirken hata: {e}", exc_info=True)
            # --- COIN CEZASI SONU ---

            if handle_snake_crash(sid):
                emissions_to_send.append({
                    'event': 'now_spectator',
                    'data': {'crashed': True, 'message': 'Çarptınız! Tekrar katılabilirsiniz.'},
                    'to': sid
                })
                lobby_needs_update = True
                
        elif sid in game_state.game_state['snakes'] and sid in game_state.game_state['players'] and sid in new_heads:
            head = new_heads[sid]
            snake = game_state.game_state['snakes'][sid]
            
            ate_food = (head['x'] == game_state.game_state['food']['x'] and head['y'] == game_state.game_state['food']['y'])
            
            # YENİ: Altın yem yeme kontrolü
            ate_golden_food = False
            if game_state.game_state.get('golden_food'):
                gold_food = game_state.game_state['golden_food']
                if head['x'] == gold_food['x'] and head['y'] == gold_food['y']:
                    ate_golden_food = True
            
            snake['body'].insert(0, head) 
            if not ate_food and not ate_golden_food: # YENİ: Koşul güncellendi (ikisini de yemezse kuyruk kısalır)
                snake['body'].pop() 
            
            if ate_food:
                food_was_eaten = True
                game_state.game_state['players'][sid]['score'] += 10
                lobby_needs_update = True 
                
                # --- COIN ÖDÜLÜ ---
                try:
                    username = game_state.lobby_users.get(sid, {}).get('name')
                    if username:
                        new_coins = auth.update_user_coins(username, config.COIN_REWARD_EAT) # auth modülünü kullan
                        if new_coins is not None:
                            emissions_to_send.append({
                                'event': 'update_coins',
                                'data': {'coins': new_coins},
                                'to': sid
                            })
                except Exception as e:
                    logging.error(f"Coin ödülü verilirken hata: {e}", exc_info=True)
                # --- COIN ÖDÜLÜ SONU ---
            
            # YENİ: Altın yem yeme mantığı
            if ate_golden_food:
                game_state.game_state['golden_food'] = None # Yemi kaldır
                game_state.game_state['boost_active_until'] = time.time() + config.BOOST_DURATION_SECONDS # Hızlanmayı başlat
                game_state.game_state['players'][sid]['score'] += 50 # Altın yem daha çok puan verir
                lobby_needs_update = True
                logging.info(f"Oyuncu {game_state.game_state['players'][sid]['name']} ALTIN YEM yedi! Hızlanma başladı.")

                # --- ALTIN COIN ÖDÜLÜ ---
                try:
                    username = game_state.lobby_users.get(sid, {}).get('name')
                    if username:
                        new_coins = auth.update_user_coins(username, config.COIN_REWARD_GOLD) # auth modülünü kullan
                        if new_coins is not None:
                            emissions_to_send.append({
                                'event': 'update_coins',
                                'data': {'coins': new_coins},
                                'to': sid
                            })
                except Exception as e:
                    logging.error(f"Altın Coin ödülü verilirken hata: {e}", exc_info=True)
                # --- ALTIN COIN ÖDÜLÜ SONU ---

    
    if food_was_eaten:
        spawn_food() 
        # YENİ: Normal yem yendiğinde, eğer altın yem yoksa, şansla altın yem oluştur
        if game_state.game_state.get('golden_food') is None and random.random() < config.GOLD_FOOD_SPAWN_CHANCE:
            spawn_golden_food()

    return emissions_to_send, lobby_needs_update