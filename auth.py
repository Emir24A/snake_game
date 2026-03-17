import logging
import json # YENİ: Envanter için JSON kullan
import config
import game_state

# YENİ: Placeholder profil resmi URL'si
DEFAULT_PROFILE_IMG = 'https://placehold.co/100x100/34495e/ecf0f1?text=U'

# YENİ: Helper fonksiyon - kullanıcı verisini satırdan ayrıştırma
def _parse_user_line(line):
    """Kullanıcı TXT satırını ayrıştırır ve (password, coins, inventory, selected_skin, profile_img_url) döndürür."""
    # Eski formatı desteklemek için 5 yerine 6 parça bekliyoruz (index 0: username, 1: password, 2: coins, 3: inventory, 4: selected_skin, 5: profile_img_url)
    parts = line.strip().split(':', 5)
    
    # Parçaları güvenli bir şekilde çıkar
    password = parts[1] if len(parts) > 1 else None
    
    # Coins
    coins = config.DEFAULT_STARTING_COINS
    if len(parts) > 2:
        try:
            coins = int(parts[2])
        except ValueError:
            pass
            
    # Inventory
    inventory = config.DEFAULT_INVENTORY[:]
    if len(parts) > 3 and parts[3]:
        try:
            # Buradaki JSON.loads, bazen boş string ('') gelebilir.
            loaded_inv = json.loads(parts[3])
            if isinstance(loaded_inv, list):
                # ÖNEMLİ DÜZELTME: Yüklenen envantere DEFAULT derinin eklenmesini sağla (eğer unutulmuşsa)
                if config.DEFAULT_INVENTORY[0] not in loaded_inv:
                    # Default skini envanterin başına ekleyerek tutarlılığı sağlıyoruz.
                    inventory = config.DEFAULT_INVENTORY + loaded_inv 
                else:
                    inventory = loaded_inv
            else:
                 inventory = config.DEFAULT_INVENTORY[:]
        except (json.JSONDecodeError, TypeError):
            logging.warning(f"Kullanıcı envanteri JSON hatası veya boş, varsayılan envanter kullanılıyor.")
            inventory = config.DEFAULT_INVENTORY[:]
            
    # Selected Skin
    selected_skin = config.DEFAULT_INVENTORY[0]
    if len(parts) > 4 and parts[4] and parts[4] in config.SHOP_SKINS:
        selected_skin = parts[4]
        # YENİ: Seçili deri envanterde değilse (bu bir hatadır), varsayılana geri dön.
        if selected_skin not in inventory: 
            selected_skin = config.DEFAULT_INVENTORY[0]
            
    # YENİ: Profile Img URL
    profile_img_url = DEFAULT_PROFILE_IMG
    if len(parts) > 5 and parts[5]:
        profile_img_url = parts[5]

    return (password, coins, inventory, selected_skin, profile_img_url)

def _get_user_data_line(username, password, coins, inventory, selected_skin, profile_img_url):
    """Kullanıcı verilerini TXT satırı formatına dönüştürür."""
    inventory_json = json.dumps(inventory)
    # Yeni format: username:password:coins:inventory_json:selected_skin:profile_img_url
    return f"{username}:{password}:{coins}:{inventory_json}:{selected_skin}:{profile_img_url}\n"


def setup_users_file():
    """Kullanıcı 'users.txt' dosyasının var olduğundan emin olur."""
    try:
        with game_state.users_file_lock:
            with open(config.USERS_FILE, 'a') as f:
                pass 
        logging.info(f"Kullanıcı dosyası '{config.USERS_FILE}' başarıyla kuruldu veya zaten mevcut.")
    except Exception as e:
        logging.error(f"Users.txt kurulumu başarısız: {e}", exc_info=True)


def update_user_data(username, coin_change=0, new_skin_to_add=None, new_selected_skin=None, new_password=None, new_profile_img_url=None):
    """
    Kullanıcının coin, envanter, seçili deri, şifre veya profil resmini günceller.
    Güncel (coins, inventory, selected_skin, profile_img_url) veya None döndürür.
    """
    result = None
    with game_state.users_file_lock:
        lines = []
        user_found = False
        try:
            with open(config.USERS_FILE, 'r') as f:
                lines = f.readlines()
            
            updated_lines = []
            for line in lines:
                line = line.strip()
                if not line:
                    continue
                
                parts = line.split(':', 5)
                
                if parts[0] == username:
                    user_found = True
                    # Mevcut veriyi ayrıştır
                    stored_password, current_coins, current_inventory, current_selected_skin, current_profile_img = _parse_user_line(line)
                    
                    # 1. Coin Güncellemesi
                    new_coins = max(0, current_coins + coin_change)
                    
                    # 2. Envanter Güncellemesi
                    new_inventory = current_inventory[:]
                    if new_skin_to_add and new_skin_to_add not in new_inventory:
                        new_inventory.append(new_skin_to_add)
                        
                    # 3. Seçili Deri Güncellemesi
                    final_selected_skin = new_selected_skin if new_selected_skin and new_selected_skin in new_inventory else current_selected_skin
                    
                    # 4. Şifre Güncellemesi
                    final_password = new_password if new_password else stored_password
                    
                    # 5. Profil Fotoğrafı Güncellemesi
                    final_profile_img = new_profile_img_url if new_profile_img_url else current_profile_img
                    
                    
                    result = (new_coins, new_inventory, final_selected_skin, final_profile_img)
                    updated_lines.append(_get_user_data_line(username, final_password, new_coins, new_inventory, final_selected_skin, final_profile_img))
                else:
                    updated_lines.append(f"{line}\n")
            
            if user_found:
                with open(config.USERS_FILE, 'w') as f:
                    f.writelines(updated_lines)

        except FileNotFoundError:
            logging.warning(f"Kullanıcı verisi güncellenemedi, {config.USERS_FILE} bulunamadı.")
            return None
        except Exception as e:
            logging.error(f"Kullanıcı verisi güncellenirken TXT hatası: {e}", exc_info=True)
            return None 

    return result

# Eski update_user_coins'in yerine bunu kullanacağız, ancak geriye dönük uyumluluk için bırakıyorum ve yönlendiriyorum.
def update_user_coins(username, amount_change):
    """
    Bir kullanıcının coin miktarını kilitli bir şekilde günceller.
    Güncel coin miktarını döndürür.
    """
    result = update_user_data(username, coin_change=amount_change)
    return result[0] if result else None

def register_user(username, password):
    """
    Yeni kullanıcıyı TXT dosyasına kaydetmeye çalışır.
    (Başarı Durumu, Mesaj, Coin, Envanter, Seçili Deri, Profil Fotoğrafı URL'si) döndürür.
    """
    with game_state.users_file_lock:
        try:
            user_exists = False
            try:
                with open(config.USERS_FILE, 'r') as f:
                    for line in f:
                        if line.startswith(f"{username}:"):
                            user_exists = True
                            break
            except FileNotFoundError:
                pass 
            
            if user_exists:
                return (False, 'Bu kullanıcı adı zaten alınmış.', 0, [], config.DEFAULT_SKIN_COLOR, DEFAULT_PROFILE_IMG)
                
            # YENİ: Coin, Envanter, Seçili Deri ve Profil Resmi ile birlikte kaydet
            line_to_write = _get_user_data_line(
                username, 
                password, 
                config.DEFAULT_STARTING_COINS, 
                config.DEFAULT_INVENTORY, 
                config.DEFAULT_INVENTORY[0],
                DEFAULT_PROFILE_IMG
            )
            with open(config.USERS_FILE, 'a') as f:
                f.write(line_to_write)

        except Exception as e:
            logging.error(f"TXT Kayıt sırasında dosya hatası: {e}", exc_info=True)
            return (False, 'Sunucu hatası. Lütfen tekrar deneyin.', 0, [], config.DEFAULT_SKIN_COLOR, DEFAULT_PROFILE_IMG)

    logging.info(f"Yeni kullanıcı kayıt oldu (TXT): {username}")
    
    # Başarı durumunda tam kullanıcı verilerini döndür
    return (
        True, 
        "Kayıt başarılı", 
        config.DEFAULT_STARTING_COINS, 
        config.DEFAULT_INVENTORY, 
        config.DEFAULT_INVENTORY[0],
        DEFAULT_PROFILE_IMG
    )


def login_user(username, password):
    """
    Kullanıcıyı TXT dosyasından doğrulamaya çalışır.
    (Başarı Durumu, Mesaj, Coin, Envanter, Seçili Deri, Profil Fotoğrafı URL'si) döndürür.
    """
    stored_password = None
    coins = 0
    inventory = []
    selected_skin = config.DEFAULT_SKIN_COLOR
    profile_img_url = DEFAULT_PROFILE_IMG
    user_found = False

    with game_state.users_file_lock:
        try:
            with open(config.USERS_FILE, 'r') as f:
                for line in f:
                    if line.startswith(f"{username}:"):
                        user_found = True
                        
                        # YENİ: Ayrıştırma helper fonksiyonunu kullan
                        stored_password, coins, inventory, selected_skin, profile_img_url = _parse_user_line(line)
                        break
        except FileNotFoundError:
            logging.warning(f"Login denemesi ama {config.USERS_FILE} bulunamadı.")
            pass 
        except Exception as e:
            logging.error(f"TXT Giriş sırasında dosya hatası: {e}", exc_info=True)
            return (False, 'Sunucu hatası. Lütfen tekrar deneyin.', 0, [], config.DEFAULT_SKIN_COLOR, DEFAULT_PROFILE_IMG)

    if not user_found:
        return (False, 'Kullanıcı adı veya şifre hatalı.', 0, [], config.DEFAULT_SKIN_COLOR, DEFAULT_PROFILE_IMG)
        
    if stored_password == password:
        logging.info(f"Kullanıcı giriş yaptı (TXT): {username}")
        
        # Başarı durumunda tam kullanıcı verilerini döndür
        return (
            True, 
            "Giriş başarılı", 
            coins, 
            inventory, 
            selected_skin,
            profile_img_url
        )
    else:
        return (False, 'Kullanıcı adı veya şifre hatalı.', 0, [], config.DEFAULT_SKIN_COLOR, DEFAULT_PROFILE_IMG)