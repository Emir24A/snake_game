// =========================================================================
// BÖLÜM 1: GLOBAL TANIMLAR, DEĞİŞKENLER VE DOM REFERANSLARI
// =========================================================================
    
// --- GLOBAL DEĞİŞKENLER VE DOM REFERANSLARI ---
const canvas = document.getElementById('game-canvas');
const ctx = canvas.getContext('2d');

let BOARD_WIDTH = 30; 
let BOARD_HEIGHT = 30; 
let TILE_SIZE = 20; 

// UI Elementleri (Genel ve Ana Yapı)
const mainWrapper = document.getElementById('main-wrapper');
const leaderboard = document.getElementById('leaderboard');
const lobbyList = document.getElementById('lobby-list'); 
const chatMessages = document.getElementById('chat-messages');
const chatInput = document.getElementById('chat-input');
const chatSend = document.getElementById('chat-send');

// Header Elemanları
const headerCoinDisplay = document.getElementById('header-coin-display');
const headerUsernameText = document.getElementById('header-username-text');
const headerProfileImg = document.getElementById('header-profile-img');

// Giriş/Kayıt Modalı
const authModal = document.getElementById('auth-modal');
const loginForm = document.getElementById('login-form');
const registerForm = document.getElementById('register-form');
const authErrorMessage = document.getElementById('auth-error-message');

const loginUsernameInput = document.getElementById('login-username-input');
const loginPasswordInput = document.getElementById('login-password-input');
const loginButton = document.getElementById('login-button');

const registerUsernameInput = document.getElementById('register-username-input');
const registerPasswordInput = document.getElementById('register-password-input');
const registerButton = document.getElementById('register-button');

const toggleToRegister = document.getElementById('toggle-to-register');
const toggleToLogin = document.getElementById('toggle-to-login');

// Oyuna Katılma UI
const joinControls = document.getElementById('join-controls');
const leaveControls = document.getElementById('leave-controls');
const joinGameButton = document.getElementById('join-game-button');
const leaveGameButton = document.getElementById('leave-game-button');
const playingAsText = document.getElementById('playing-as-text');
const crashMessage = document.getElementById('crash-message');
const playerCoinText = document.getElementById('player-coin-text'); 

// Mağaza UI
const shopModal = document.getElementById('shop-modal');
const openShopButton = document.getElementById('open-shop-button');
const closeShopButton = document.getElementById('close-shop-button');
const shopCoinDisplay = document.getElementById('shop-coin-display');
const shopItemsContainer = document.getElementById('shop-items-container');
const inventoryItemsContainer = document.getElementById('inventory-items-container');
const purchaseMessage = document.getElementById('purchase-message');

// Profil UI
const profileModal = document.getElementById('profile-modal');
const openProfileButton = document.getElementById('open-profile-button');
const closeProfileButton = document.getElementById('close-profile-button');
const profileUsername = document.getElementById('profile-username');
const profileCoinDisplay = document.getElementById('profile-coin-display');
const profileImgDisplay = document.getElementById('profile-img-display');
const newPasswordInput = document.getElementById('new-password-input');
const newImgUrlInput = document.getElementById('new-img-url-input');
const saveProfileButton = document.getElementById('save-profile-button');
const profileUpdateMessage = document.getElementById('profile-update-message');


// UI Elementleri (Sadece Ses)
const toggleAudioButton = document.getElementById('toggle-audio-button'); 
const remoteAudioContainer = document.getElementById('remote-audio-container'); 

// Gemini Yorum Paneli
const geminiCommentaryPanel = document.getElementById('gemini-commentary-panel');
const geminiCommentText = document.getElementById('gemini-comment-text');
const geminiCommentTime = document.getElementById('gemini-comment-time');


// SocketIO
const socket = io();
let myPlayerId = null; 
let myName = ""; 
let myProfileImg = "";
let lastGameState = null; // Son durumu yeniden çizim için sakla

// Envanter ve Mağaza Verisi
let myInventory = [];
let myCoins = 0;
let mySelectedSkin = 'Default';
let shopItems = {}; // Sunucudan gelecek SHOP_SKINS verisi

// WebRTC Değişkenleri (Sadece Ses)
const pcConfig = {
    iceServers: [ { urls: 'stun:stun.l.google.com:19302' } ]
};
let localStream = null;
let peerConnections = {}; 


// =========================================================================
// BÖLÜM 2: RENDER VE UI FONKSİYONLARI (Oyun, Lobi, Sohbet, Mağaza)
// =========================================================================

// --- CANVAS BOYUTLANDIRMA ---
function resizeCanvas() {
    if (!lastGameState) {
        canvas.width = canvas.clientWidth;
        canvas.height = canvas.clientHeight; 
        TILE_SIZE = canvas.width / BOARD_WIDTH;
        return;
    }; 

    canvas.width = canvas.clientWidth;
    canvas.height = canvas.clientHeight; 
    
    // Canvas'ın kare kalmasını sağlamak için min boyutunu al
    const size = Math.min(canvas.clientWidth, canvas.clientHeight);
    canvas.width = size;
    canvas.height = size;

    TILE_SIZE = canvas.width / BOARD_WIDTH;
    
    renderGame(lastGameState);
}

// --- RENK VE ÇİZİM YARDIMCILARI ---
function clearCanvas() {
    ctx.fillStyle = '#0c0c0c'; 
    ctx.fillRect(0, 0, canvas.width, canvas.height);
}

function drawTile(x, y, color) {
    ctx.fillStyle = color;
    ctx.fillRect(x * TILE_SIZE, y * TILE_SIZE, TILE_SIZE - 0.5, TILE_SIZE - 0.5); 
}

function makeColorLighter(hex) {
    try {
        let r = parseInt(hex.slice(1, 3), 16);
        let g = parseInt(hex.slice(3, 5), 16);
        let b = parseInt(hex.slice(5, 7), 16);
        r = Math.min(255, r + 50);
        g = Math.min(255, g + 50);
        b = Math.min(255, b + 50);
        return `#${r.toString(16).padStart(2, '0')}${g.toString(16).padStart(2, '0')}${b.toString(16).padStart(2, '0')}`;
    } catch(e) { 
        return hex; 
    }
}

// --- OYUN ALANI RENDER ---
function renderGame(state) {
    if (!state) return;

    BOARD_WIDTH = state.board_size.width;
    BOARD_HEIGHT = state.board_size.height;
    
    if (canvas.width > 0) {
        TILE_SIZE = canvas.width / BOARD_WIDTH; 
    }

    clearCanvas();

    // Yemler
    drawTile(state.food.x, state.food.y, '#f1c40f'); 
    if (state.golden_food) {
        drawTile(state.golden_food.x, state.golden_food.y, '#FFD700'); 
    }

    // Yılanlar
    for (const sid in state.snakes) {
        const snake = state.snakes[sid];
        snake.body.forEach((segment, index) => {
            const color = index === 0 ? makeColorLighter(snake.color) : snake.color;
            drawTile(segment.x, segment.y, color);
        });
    }

    // Liderlik Tablosunu Güncelle
    leaderboard.innerHTML = ""; 
    const sortedPlayers = Object.values(state.players).sort((a, b) => b.score - a.score);
    
    sortedPlayers.forEach(player => {
        const playerEl = document.createElement('div');
        playerEl.className = 'font-semibold mb-1 truncate';
        playerEl.textContent = `${player.name}: ${player.score}`;
        playerEl.style.color = player.color;

        if (player.name === myName) { 
            playerEl.classList.add('bg-gray-600', 'rounded', 'px-1');
        }
        
        leaderboard.appendChild(playerEl);
    });
}

// --- LOBİ RENDER ---
function renderLobby(lobby_list) {
    lobbyList.innerHTML = ""; 
    
    lobby_list.forEach(user => {
        const userEl = document.createElement('div');
        userEl.className = 'flex items-center justify-between mb-1';
        
        const nameContainer = document.createElement('div');
        nameContainer.className = 'flex items-center truncate';

        const nameSpan = document.createElement('span');
        nameSpan.className = 'font-semibold';
        nameSpan.style.color = user.color; 
        nameSpan.textContent = user.name;
        nameContainer.appendChild(nameSpan);

        const statusSpan = document.createElement('span');
        statusSpan.className = 'text-xs ml-2';
        statusSpan.textContent = user.is_playing ? '(Oyunda)' : '(İzleyici)';
        statusSpan.classList.add(user.is_playing ? 'text-green-400' : 'text-gray-400');
        nameContainer.appendChild(statusSpan);
        
        userEl.appendChild(nameContainer);

        if (user.is_in_voice) {
            const micIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
            micIcon.classList.add('mic-icon', 'text-blue-400', 'flex-shrink-0');
            const useEl = document.createElementNS("http://www.w3.org/2000/svg", "use");
            useEl.setAttributeNS("http://www.w3.org/1999/xlink", "href", "#icon-mic");
            micIcon.appendChild(useEl);
            userEl.appendChild(micIcon);
        }
        
        if (user.name === myName) {
            userEl.classList.add('bg-gray-600', 'rounded', 'px-1');
        }
        
        lobbyList.appendChild(userEl);
    });
}

// --- CHAT RENDER ---
function addChatMessage(message) {
    const msgElement = document.createElement('div');
    msgElement.classList.add('mb-1', 'break-words');
    
    const safeTime = document.createTextNode(`[${message.timestamp}] `);
    const safeName = document.createTextNode(message.name);
    const safeText = document.createTextNode(message.text);

    const timeSpan = document.createElement('span');
    timeSpan.className = 'text-gray-400 text-xs mr-1';
    timeSpan.appendChild(safeTime);

    const nameSpan = document.createElement('span');
    nameSpan.className = 'font-bold';
    nameSpan.appendChild(safeName);
    nameSpan.style.color = message.color || '#999999'; 

    msgElement.appendChild(timeSpan);
    msgElement.appendChild(nameSpan);
    
    if (message.is_in_voice) {
        const micIcon = document.createElementNS("http://www.w3.org/2000/svg", "svg");
        micIcon.classList.add('mic-icon', 'text-blue-400');
        const useEl = document.createElementNS("http://www.w3.org/2000/svg", "use");
        useEl.setAttributeNS("http://www.w3.org/1999/xlink", "href", "#icon-mic");
            micIcon.appendChild(useEl);
        msgElement.appendChild(micIcon);
    }

    msgElement.append(': '); 
    msgElement.appendChild(safeText);

    chatMessages.appendChild(msgElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;
}

function loadChatHistory(history) {
    chatMessages.innerHTML = ""; 
    history.forEach(addChatMessage);
}

// --- MAĞAZA VE ENVANTER RENDER FONKSİYONLARI ---

function createShopItemCard(key, item, isOwned, isSelected) {
    const card = document.createElement('div');
    // Stil: isSelected ise özel border/arka plan, değilse normal/hover
    card.className = `p-4 rounded-lg shadow-xl transition-all duration-200 border-2 ${isSelected ? 'border-purple-400 bg-purple-900/50' : 'border-gray-700 bg-gray-700 hover:bg-gray-600'}`;

    const emoji = item.emoji || '❓';
    
    const actionButton = document.createElement('button');
    actionButton.className = 'mt-3 main-button text-white w-full';
    actionButton.dataset.key = key;

    if (isOwned) {
        // ENVANTER KARTI
        actionButton.textContent = isSelected ? 'Seçili' : 'Seç';
        actionButton.classList.add(isSelected ? 'bg-purple-500 opacity-80' : 'bg-blue-600 hover:bg-blue-500');
        actionButton.onclick = () => selectSkin(key);
        actionButton.disabled = isSelected;

        card.innerHTML = `
            <div class="text-4xl text-center mb-3" style="color: ${item.color};">${emoji}</div>
            <p class="font-bold text-xl text-center truncate">${key}</p>
            <p class="text-sm text-center text-gray-300 mb-2">Envanterinizde</p>
        `;
    } else {
        // MAĞAZA KARTI
        actionButton.textContent = `Satın Al (${item.price} 💰)`;
        actionButton.classList.add('bg-green-600 hover:bg-green-500');
        actionButton.onclick = () => buyItem(key);
        
        // Eğer yeterli coin yoksa butonu devre dışı bırak
        if (myCoins < item.price) {
             actionButton.classList.remove('bg-green-600', 'hover:bg-green-500');
             actionButton.classList.add('bg-gray-500', 'cursor-not-allowed', 'opacity-50');
             actionButton.disabled = true;
        }

        card.innerHTML = `
            <div class="text-4xl text-center mb-3" style="color: ${item.color};">${emoji}</div>
            <p class="font-bold text-xl text-center truncate">${key}</p>
            <p class="text-sm text-center text-yellow-400 mb-2">Fiyat: ${item.price} 💰</p>
        `;
    }
    
    card.appendChild(actionButton);
    return card;
}

function renderShopAndInventory() {
    shopCoinDisplay.textContent = myCoins;
    shopItemsContainer.innerHTML = '';
    inventoryItemsContainer.innerHTML = '';
    
    let shopCount = 0;
    let inventoryCount = 0;

    console.log(`[Shop Render] Starting render. Total items in shopItems: ${Object.keys(shopItems).length}`); 
    console.log(`[Shop Render] Current Inventory: ${myInventory.join(', ')}`); 

    for (const key in shopItems) {
        if (!shopItems.hasOwnProperty(key)) continue; 
        
        const item = shopItems[key];
        const isOwned = myInventory.includes(key);
        const isSelected = mySelectedSkin === key;

        try {
            // Fiyatı 0 olan (Default) ürünler asla Satın Alınabilirler listesine düşmemeli.
            if (isOwned) {
                const card = createShopItemCard(key, item, isOwned, isSelected);
                inventoryItemsContainer.appendChild(card);
                inventoryCount++;
                console.log(`[Shop Debug] Item '${key}' (Price: ${item.price}) added to Inventory. (Owned: ${isOwned})`); 
            } 
            // Satın alınabilir olması için: Fiyatı 0'dan büyük OLMALI VE Sahip olunmamış OLMALI
            else if (item.price > 0 && !isOwned) {
                const card = createShopItemCard(key, item, isOwned, isSelected);
                shopItemsContainer.appendChild(card);
                shopCount++;
                console.log(`[Shop Debug] Item '${key}' (Price: ${item.price}) added to Shop.`); 
            } else {
                 // Bu genellikle sadece 'Default' öğesi (fiyatı 0) ve zaten sahip olunan diğer öğeler için geçerlidir.
                 console.log(`[Shop Debug] Item '${key}' skipped (Price is 0 or already owned).`); 
            }
        } catch(e) {
            console.error(`[Shop Error] Rendering card for ${key} failed:`, e);
        }
    }
    
    // Eğer Mağaza ve Envanter boşsa bilgilendirme mesajı göster
    if (shopCount === 0) {
        shopItemsContainer.innerHTML = '<p class="text-gray-400 p-4 text-center">Şu anda satın alınabilir yeni bir deri bulunmamaktadır. Harika deriler yakında geliyor!</p>';
    }
    if (inventoryCount === 0) {
        // auth.py düzeltmesiyle bu durum nadiren oluşmalı, ancak yine de mesajı göster.
        inventoryItemsContainer.innerHTML = '<p class="text-gray-400 p-4 text-center">Envanterinizde henüz bir deri bulunmamaktadır.</p>';
    }

    console.log(`[Shop Render] Completed. Shop Items: ${shopCount}, Inventory Items: ${inventoryCount}`); // DEBUG LOG
}

// --- PROFİL UI GÜNCELLEME ---
function updateProfileUI() {
// ... (Kalan fonksiyonlar aynı)
    // Header Güncelleme
    playerCoinText.textContent = myCoins;
    headerUsernameText.textContent = myName;
    headerProfileImg.src = myProfileImg;
    headerProfileImg.onerror = function() {
        this.onerror = null; 
        this.src = 'https://placehold.co/100x100/34495e/ecf0f1?text=U'; // Fallback
    };

    // Profil Modal Güncelleme
    profileUsername.textContent = myName;
    profileCoinDisplay.textContent = myCoins;
    profileImgDisplay.src = myProfileImg;
    profileImgDisplay.onerror = headerProfileImg.onerror; // Aynı fallback mantığı
    
    // Şifre alanını temizle
    newPasswordInput.value = '';
    newImgUrlInput.value = myProfileImg === 'https://placehold.co/100x100/34495e/ecf0f1?text=U' ? '' : myProfileImg;
}

// --- MESAJ GÖSTERİM YARDIMCILARI ---
function showShopMessage(message, isSuccess = true) {
    purchaseMessage.textContent = message;
    purchaseMessage.classList.remove('hidden', 'bg-red-900', 'bg-green-900');
    purchaseMessage.classList.add(isSuccess ? 'bg-green-900/50' : 'bg-red-900/50');
    
    setTimeout(() => {
        purchaseMessage.classList.add('hidden');
    }, 5000);
}

function showProfileMessage(message, isSuccess = true) {
    profileUpdateMessage.textContent = message;
    profileUpdateMessage.classList.remove('hidden', 'bg-red-900', 'bg-green-900');
    profileUpdateMessage.classList.add(isSuccess ? 'bg-green-900/50' : 'bg-red-900/50');
    
    setTimeout(() => {
        profileUpdateMessage.classList.add('hidden');
    }, 5000);
}

function showAuthError(message) {
    authErrorMessage.textContent = message;
    authErrorMessage.classList.remove('hidden');
}
function clearAuthError() {
    authErrorMessage.textContent = '';
    authErrorMessage.classList.add('hidden');
}

// --- MODAL İŞLEMLERİ ---
function buyItem(key) {
    const item = shopItems[key];
    if (!item) return;

    if (myCoins < item.price) {
        showShopMessage(`Yeterli coin yok! Bu ürün için ${item.price} 💰 gerekiyor.`, false);
        return;
    }
    
    showShopMessage(`"${key}" satın alınıyor...`, true);
    socket.emit('buy_item', { item_key: key });
}

function selectSkin(key) {
     if (!myInventory.includes(key)) return;
     
     showShopMessage(`"${key}" seçiliyor...`, true);
     socket.emit('select_skin', { skin_key: key });
}


// =========================================================================
// BÖLÜM 3: WEBRTC SESLİ SOHBET MANTIĞI
// =========================================================================
    
// --- WebRTC FONKSİYONLARI (SADECE SES) ---

async function toggleAudio() {
    if (localStream) {
        stopAudioAndLeave();
    } else {
        try {
            const stream = await navigator.mediaDevices.getUserMedia({ audio: true, video: false });
            localStream = stream;
            toggleAudioButton.textContent = 'Sesli Sohbetten Çık';
            toggleAudioButton.classList.remove('bg-blue-600', 'hover:bg-blue-700');
            toggleAudioButton.classList.add('bg-red-600', 'hover:bg-red-700');
            
            socket.emit('join_room', { room: 'snake_webtc_room' });
        } catch (err) {
            console.error("Mikrofon erişim hatası:", err);
            // Custom modal kullan! (Şimdilik console.error yeterli)
        }
    }
}

function stopAudioAndLeave() {
    if (localStream) {
        localStream.getTracks().forEach(track => track.stop());
        localStream = null;
    }
    toggleAudioButton.textContent = 'Sesli Sohbete Katıl';
    toggleAudioButton.classList.remove('bg-red-600', 'hover:bg-red-700');
    toggleAudioButton.classList.add('bg-blue-600', 'hover:bg-blue-700');

    for (const sid in peerConnections) {
        removeUser(sid);
    }
    peerConnections = {}; 
    socket.emit('leave_room'); 
}

function createPeerConnection(targetSID, amIOfferer) {
    const pc = new RTCPeerConnection(pcConfig);
    peerConnections[targetSID] = pc;
    if (localStream) {
        localStream.getTracks().forEach(track => {
            pc.addTrack(track, localStream);
        });
    }
    pc.onicecandidate = (event) => {
        if (event.candidate) {
            socket.emit('ice_candidate', {
                target: targetSID,
                candidate: event.candidate
            });
        }
    };
    pc.ontrack = (event) => {
        let remoteAudio = document.getElementById('remote_' + targetSID);
        if (!remoteAudio) {
            remoteAudio = document.createElement('audio');
            remoteAudio.id = 'remote_' + targetSID;
            remoteAudio.autoplay = true;
            remoteAudio.playsinline = true;
            remoteAudioContainer.appendChild(remoteAudio);
        }
        remoteAudio.srcObject = event.streams[0];
    };
    if (amIOfferer) {
        pc.createOffer()
            .then(offer => pc.setLocalDescription(offer))
            .then(() => {
                socket.emit('offer', {
                    target: targetSID,
                    offer: pc.localDescription
                });
            })
            .catch(e => console.error("Offer oluşturma hatası:", e));
    }
}

function removeUser(sid) {
    const remoteAudio = document.getElementById('remote_' + sid); 
    if (remoteAudio) {
        remoteAudio.remove();
    }
    if (peerConnections[sid]) {
        peerConnections[sid].close();
        delete peerConnections[sid];
    }
    console.log(`Kullanıcı ayrıldı (WebRTC): ${sid}`);
}


// =========================================================================
// BÖLÜM 4: OLAY DİNLEYİCİLERİ (EVENTS) VE ANA AKIŞ
// =========================================================================

// --- OLAY DİNLEYİCİLERİ (KLAVYE, BUTONLAR, INPUTLAR) ---

// --- AUTH Butonları ---
document.getElementById('toggle-to-register').addEventListener('click', () => {
    loginForm.classList.add('hidden');
    registerForm.classList.remove('hidden');
    clearAuthError();
});

document.getElementById('toggle-to-login').addEventListener('click', () => {
    registerForm.classList.add('hidden');
    loginForm.classList.remove('hidden');
    clearAuthError();
});

document.getElementById('login-button').addEventListener('click', () => {
    const username = loginUsernameInput.value.trim();
    const password = loginPasswordInput.value.trim();
    if (username && password) {
        socket.emit('login', { 'username': username, 'password': password });
    } else {
        showAuthError('Kullanıcı adı ve şifre boş olamaz.');
    }
});
document.getElementById('login-password-input').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') loginButton.click();
});

document.getElementById('register-button').addEventListener('click', () => {
    const username = registerUsernameInput.value.trim();
    const password = registerPasswordInput.value.trim();
    if (username && password) {
        socket.emit('register', { 'username': username, 'password': password });
    } else {
        showAuthError('Kullanıcı adı ve şifre boş olamaz.');
    }
});
document.getElementById('register-password-input').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') registerButton.click();
});

// --- OYUN/SOHBET Butonları ---
document.getElementById('join-game-button').addEventListener('click', () => {
    socket.emit('join_game');
});

document.getElementById('leave-game-button').addEventListener('click', () => {
    socket.emit('leave_game');
});

function sendMessage() {
    const message = chatInput.value.trim();
    if (message) {
        socket.emit('send_message', { 'message': message });
        chatInput.value = ''; 
    }
}
document.getElementById('chat-send').addEventListener('click', sendMessage);
document.getElementById('chat-input').addEventListener('keypress', (e) => {
    if (e.key === 'Enter') sendMessage();
});

function sendMove(direction) {
    if (!myPlayerId) return;
    socket.emit('player_move', { 'direction': direction });
}

// --- MAĞAZA Butonları ---
document.getElementById('open-shop-button').addEventListener('click', () => {
    shopModal.classList.remove('hidden');
    shopModal.classList.add('flex');
    socket.emit('get_shop_data'); // Mağaza verilerini iste
    purchaseMessage.classList.add('hidden'); 
});

document.getElementById('close-shop-button').addEventListener('click', () => {
    shopModal.classList.add('hidden');
    shopModal.classList.remove('flex');
});

// --- PROFİL Butonları ---
document.getElementById('open-profile-button').addEventListener('click', () => {
    updateProfileUI(); 
    profileModal.classList.remove('hidden');
    profileModal.classList.add('flex');
    profileUpdateMessage.classList.add('hidden'); 
});

document.getElementById('close-profile-button').addEventListener('click', () => {
    profileModal.classList.add('hidden');
    profileModal.classList.remove('flex');
});

document.getElementById('save-profile-button').addEventListener('click', () => {
    const newPassword = newPasswordInput.value.trim();
    const newImgUrl = newImgUrlInput.value.trim();
    
    if (!newPassword && !newImgUrl) {
        showProfileMessage("Lütfen değiştirmek istediğiniz şifreyi veya resim URL'sini girin.", false);
        return;
    }
    
    showProfileMessage("Profil güncelleniyor...", true);
    socket.emit('update_profile', { new_password: newPassword, new_img_url: newImgUrl });
});

// --- KLAVYE ve MOBİL Kontroller ---
document.addEventListener('keydown', (e) => {
    if (e.target.tagName === 'INPUT' || authModal.classList.contains('flex') || shopModal.classList.contains('flex') || profileModal.classList.contains('flex')) {
        return; 
    }
    if (!myPlayerId) { return; }
    
    let direction = null;
    switch (e.key) {
        case 'w': case 'W': case 'ArrowUp':
            direction = 'up'; break;
        case 's': case 'S': case 'ArrowDown':
            direction = 'down'; break;
        case 'a': case 'A': case 'ArrowLeft':
            direction = 'left'; break;
        case 'd': case 'D': case 'ArrowRight':
            direction = 'right'; break;
    }
    if (direction) {
        e.preventDefault(); 
        sendMove(direction); 
    }
});

document.getElementById('toggle-audio-button').addEventListener('click', () => {
    toggleAudio();
});

// Mobil Kontrol Tuşları Olayları
document.getElementById('mobile-up').addEventListener('touchstart', (e) => { e.preventDefault(); sendMove('up'); });
document.getElementById('mobile-down').addEventListener('touchstart', (e) => { e.preventDefault(); sendMove('down'); });
document.getElementById('mobile-left').addEventListener('touchstart', (e) => { e.preventDefault(); sendMove('left'); });
document.getElementById('mobile-right').addEventListener('touchstart', (e) => { e.preventDefault(); sendMove('right'); });

// Pencere yeniden boyutlandığında canvas'ı ayarla
window.addEventListener('resize', resizeCanvas);


// ===================================
// --- SOCKET.IO YAKALAYICILARI ---
// ===================================

// --- Temel Bağlantı ve Auth ---
socket.on('connect', () => {
    console.log('Sunucuya bağlandı. SID:', socket.id);
    myPlayerId = null;
    authModal.classList.remove('hidden'); 
    authModal.classList.add('flex');
    
    mainWrapper.classList.add('hidden');
    mainWrapper.classList.remove('flex');
    
    headerCoinDisplay.classList.add('hidden');
    openShopButton.classList.add('hidden');
    openProfileButton.classList.add('hidden');
});

socket.on('disconnect', () => {
    console.log('Sunucu bağlantısı koptu.');
    myPlayerId = null;
    authModal.classList.remove('hidden'); 
    authModal.classList.add('flex');
    
    mainWrapper.classList.add('hidden');
    mainWrapper.classList.remove('flex');
    
    myCoins = 0; 
    myInventory = []; 

    for (const sid in peerConnections) { removeUser(sid); }
    peerConnections = {}; 
    if (localStream) { stopAudioAndLeave(); }
});

socket.on('auth_success', (data) => {
    myName = data.name; 
    myCoins = data.coins; 
    myInventory = data.inventory; 
    mySelectedSkin = data.selected_skin; 
    myProfileImg = data.profile_img; 
    
    authModal.classList.add('hidden'); 
    authModal.classList.remove('flex'); 

    mainWrapper.classList.remove('hidden'); 
    mainWrapper.classList.add('flex');
    playingAsText.textContent = myName; 

    headerCoinDisplay.classList.remove('hidden');
    openShopButton.classList.remove('hidden');
    openProfileButton.classList.remove('hidden');
    updateProfileUI(); 
    
    setTimeout(resizeCanvas, 0); 
});

socket.on('auth_error', (data) => {
    showAuthError(data.message);
});

socket.on('profile_update_result', (data) => {
    showProfileMessage(data.message, data.success);
    if (data.success) {
        myProfileImg = data.new_profile_img;
        updateProfileUI(); 
    }
});

// --- Oyun ve Lobi ---
socket.on('assign_player', (data) => {
    myPlayerId = data.player_id;
    
    joinControls.classList.add('hidden');
    leaveControls.classList.remove('hidden');
    crashMessage.classList.add('hidden');
});

socket.on('game_full', (data) => {
    crashMessage.textContent = data.message;
    crashMessage.classList.remove('hidden');
});

socket.on('game_state', (state) => {
    const isFirstState = !lastGameState;
    lastGameState = state; 
    
    if (isFirstState) {
        resizeCanvas();
    } else {
        renderGame(state);
    }
});

socket.on('lobby_update', (lobby_list) => {
    renderLobby(lobby_list);
});

socket.on('now_spectator', (data) => {
    myPlayerId = null; 
    joinControls.classList.remove('hidden');
    leaveControls.classList.add('hidden');

    if (data && data.crashed) {
        crashMessage.textContent = data.message;
        crashMessage.classList.remove('hidden');
    }
});

// --- Sohbet ve Spiker ---
socket.on('new_message', (message) => {
    addChatMessage(message);
});

socket.on('chat_history', (history) => {
    loadChatHistory(history);
});

socket.on('gemini_commentary', (data) => {
    geminiCommentText.textContent = data.text;
    geminiCommentTime.textContent = `(${data.timestamp})`;
    geminiCommentaryPanel.classList.remove('hidden');

    clearTimeout(window.geminiTimeout);
    window.geminiTimeout = setTimeout(() => {
        geminiCommentaryPanel.classList.add('hidden');
    }, 10000); 
});

// --- Mağaza ve Coin ---
socket.on('update_coins', (data) => {
    myCoins = data.coins;
    updateProfileUI(); 
    shopCoinDisplay.textContent = myCoins; 
});

socket.on('shop_data', (data) => {
    shopItems = data;
    console.log("Shop data received:", shopItems); 
    console.log("Inventory state:", myInventory, "Selected Skin:", mySelectedSkin); 
    renderShopAndInventory();
});

socket.on('purchase_result', (data) => {
    showShopMessage(data.message, data.success);
    
    if (data.success) {
        myCoins = data.coins;
        myInventory = data.inventory;
        updateProfileUI();
        renderShopAndInventory(); 
    }
});

socket.on('skin_selection_result', (data) => {
    showShopMessage(data.message, data.success);
    
    if (data.success) {
        mySelectedSkin = data.selected_skin;
        
        if (myPlayerId) {
            showShopMessage(data.message + " Oyun içindeki renginiz, İzlemeye Geçip tekrar Oyuna Katılmanızın ardından güncellenecektir.", data.success);
        }

        renderShopAndInventory(); 
    }
});

// --- WebRTC Olayları ---
socket.on('other_users', (data) => {
    const otherUserSIDs = data.users;
    otherUserSIDs.forEach(sid => {
        if (sid !== socket.id) { createPeerConnection(sid, true); }
    });
});

socket.on('user_joined', (data) => {
    const sid = data.sid;
    createPeerConnection(sid, false);
    console.log(`Bir kullanıcı sesli sohbete katıldı: ${sid}`);
});

socket.on('user_left', (data) => {
    removeUser(data.sid);
});

socket.on('offer', async (data) => {
    const sid = data.from;
    const offer = data.offer;
    const pc = peerConnections[sid];
    if (pc) {
        try {
            await pc.setRemoteDescription(new RTCSessionDescription(offer));
            const answer = await pc.createAnswer();
            await pc.setLocalDescription(answer);
            socket.emit('answer', { target: sid, answer: answer });
        } catch (e) {
            console.error("Offer işlenirken hata:", e);
        }
    }
});

socket.on('answer', async (data) => {
    const sid = data.from;
    const answer = data.answer;
    const pc = peerConnections[sid];
    if (pc) {
         try {
            await pc.setRemoteDescription(new RTCSessionDescription(answer));
         } catch (e) {
            console.error("Answer işlenirken hata:", e);
         }
    }
});

socket.on('ice_candidate', (data) => {
    const sid = data.from;
    const candidate = data.candidate;
        const pc = peerConnections[sid];
    if (pc) {
         try {
            pc.addIceCandidate(new RTCIceCandidate(candidate));
         } catch (e) {
            console.error("ICE adayı eklenirken hata:", e);
         }
    }
});