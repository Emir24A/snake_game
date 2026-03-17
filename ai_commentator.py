import base64
import logging
import time
from datetime import datetime
import google.generativeai as genai
import config
import game_state

gemini_model = None

def setup_gemini():
    """Gemini AI modelini yapılandırır."""
    global gemini_model
    try:
        if "BURAYA_KENDİ_BASE64_KODLU_ANAHTARINIZI_YAPIŞTIRIN" in config.ENCODED_KEY:
            raise ValueError("Lütfen config.py dosyasındaki ENCODED_KEY değişkenini güncelleyin.")
            
        API_KEY = base64.b64decode(config.ENCODED_KEY).decode('utf-8')
        genai.configure(api_key=API_KEY)
        gemini_model = genai.GenerativeModel('gemini-2.5-flash-preview-09-2025')
        logging.info("Gemini AI (Spiker) modeli başarıyla yapılandırıldı.")
    except Exception as e:
        logging.error(f"Gemini API anahtarı veya yapılandırması başarısız: {e}")
        logging.warning("Gemini Spiker özelliği devre dışı bırakıldı.")
        gemini_model = None

def get_gemini_commentary(players_list):
    """
    Liderlik tablosunu analiz eder ve Gemini'den komik bir yorum ister.
    """
    if not gemini_model:
        return None 

    try:
        if not players_list:
            leaderboard_str = "Kimse oynamıyor."
        else:
            sorted_players = sorted(players_list, key=lambda p: p['score'], reverse=True)
            leaderboard_str = ", ".join([f"{p['name']} ({p['score']} puan)" for p in sorted_players[:5]])

        combined_prompt = f"""
Sen '{config.GEMINI_COMMENTATOR_NAME}' adında bir Yılan Oyunu spikerisin. 
Görevin, oyunun mevcut durumu hakkında kısa, komik, eğlenceli ve destekleyici 
yorumlar yapmak. Asla alaycı veya aşağılayıcı olma. 
Her zaman pozitif kal. Yorumların 1-2 cümleyi geçmesin.
Sadece yorum metnini döndür.

Şu anki liderlik tablosu şöyle: [ {leaderboard_str} ]

Bu duruma göre spiker yorumunu yap:
"""
        
        response = gemini_model.generate_content(combined_prompt)
        
        return response.text.strip().replace('"', '')

    except Exception as e:
        logging.error(f"Gemini Spiker API hatası: {e}")
        return None

# YENİ: Gemini yorumları sohbet yerine doğrudan bir SocketIO event'i ile yayınlanır
def send_ai_commentary(comment_text, socketio):
    """
    Oluşturulan yorumu doğrudan bir SocketIO event'i olarak yayınlar.
    """
    chat_data = {
        'text': comment_text, 
        'timestamp': datetime.now().strftime('%H:%M')
    }
        
    logging.info(f"Gemini Spiker Yorumu: {comment_text}")
    # Tüm istemcilere özel event ile gönder
    socketio.emit('gemini_commentary', chat_data)

def gemini_commentator_thread(socketio):
    """
    Periyodik olarak liderlik tablosunu analiz edip yorum yapan ayrı bir thread.
    """
    logging.info("Gemini Spiker Thread'i başlatılıyor...")
    while True:
        try:
            time.sleep(config.GEMINI_COOLDOWN_SECONDS)
            
            players_data = []
            with game_state.game_lock:
                if not game_state.game_started or not game_state.game_state['players']:
                    continue
                players_data = list(game_state.game_state['players'].values())

            if not players_data:
                continue
                
            comment = get_gemini_commentary(players_data)
            
            if comment:
                send_ai_commentary(comment, socketio) # Yeni fonksiyon çağrısı
                
        except Exception as e:
            logging.error(f"Gemini Spiker Thread'i çöktü: {e}", exc_info=True)
            time.sleep(30)