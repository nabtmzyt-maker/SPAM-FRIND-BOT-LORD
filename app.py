import telebot
import requests
import json
import os
import time
import threading
import logging
from datetime import datetime, timedelta
from concurrent.futures import ThreadPoolExecutor, as_completed
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad
import urllib3

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ====================== الإعدادات ======================
BOT_TOKEN = "8643065114:AAFtYU_VPpe1IaFmif4uL2qM_2-s_5Ydujg"
DEVELOPER_IDS = [6129372969]  # المطورين

bot = telebot.TeleBot(BOT_TOKEN)

# ====================== التسجيل ======================
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[logging.FileHandler('bot.log', encoding='utf-8'), logging.StreamHandler()]
)
logger = logging.getLogger(__name__)

# ====================== الملفات ======================
ACCOUNTS_FILE = "accounts.json"
USERS_FILE = "users.json"
TARGETS_FILE = "user_targets.json"

def load_json(file):
    try:
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    except:
        return {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4, ensure_ascii=False)

ACCOUNTS = load_json(ACCOUNTS_FILE)
USERS = load_json(USERS_FILE)          # {user_id: {"expiry": timestamp, "added_at": timestamp}}
USER_TARGETS = load_json(TARGETS_FILE) # {user_id: [target1, target2, ...]}

# ====================== دوال إدارة المستخدمين (الاشتراك) ======================
def is_developer(user_id):
    return user_id in DEVELOPER_IDS

def get_user_expiry(user_id):
    user_id = str(user_id)
    if user_id in USERS:
        expiry = USERS[user_id].get("expiry")
        if expiry:
            return datetime.fromtimestamp(expiry)
    return None

def is_user_allowed(user_id):
    if is_developer(user_id):
        return True
    expiry = get_user_expiry(user_id)
    return expiry and expiry > datetime.now()

def add_user(user_id, days):
    user_id = str(user_id)
    expiry = datetime.now() + timedelta(days=days)
    USERS[user_id] = {"expiry": expiry.timestamp(), "added_at": datetime.now().timestamp()}
    save_json(USERS_FILE, USERS)
    logger.info(f"تم إضافة المستخدم {user_id} لمدة {days} يوم")

def remove_user(user_id):
    user_id = str(user_id)
    if user_id in USERS:
        del USERS[user_id]
        save_json(USERS_FILE, USERS)
        return True
    return False

def set_user_expiry(user_id, days):
    user_id = str(user_id)
    if user_id not in USERS:
        return False
    expiry = datetime.now() + timedelta(days=days)
    USERS[user_id]["expiry"] = expiry.timestamp()
    save_json(USERS_FILE, USERS)
    return True

# ====================== دوال إدارة الأهداف ======================
def get_user_targets(user_id):
    user_id = str(user_id)
    return USER_TARGETS.get(user_id, [])

def add_target(user_id, target):
    user_id = str(user_id)
    targets = USER_TARGETS.get(user_id, [])
    if target not in targets:
        targets.append(target)
        USER_TARGETS[user_id] = targets
        save_json(TARGETS_FILE, USER_TARGETS)
        return True
    return False

def remove_target(user_id, target):
    user_id = str(user_id)
    targets = USER_TARGETS.get(user_id, [])
    if target in targets:
        targets.remove(target)
        if targets:
            USER_TARGETS[user_id] = targets
        else:
            del USER_TARGETS[user_id]
        save_json(TARGETS_FILE, USER_TARGETS)
        return True
    return False

# ====================== دوال التشفير ======================
ENCRYPTION_KEY = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
ENCRYPTION_IV = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
TEMPLATE_DATA = bytes.fromhex("1a13323032362d30362d32362031343a35353a3339220966726565206669726528013a07322e3132372e354232416e64726f6964204f532039202f204150492d3238202850492f72656c2e636a772e32303232303531382e313134313333294a0848616e6468656c64520c52656c69616e6365204a696f5a045749464960800a68d00572033234307a287838362d3634205353453320535345342e3120535345342e3220415658207c2032343030207c20348001c02e8a010f416472656e6f2028544d292036343092010d4f70656e474c20455320332e309a012b476f6f676c657c33663234633730382d376561312d343832302d626263342d343062613363663534633132a2010c3135322e35392e3134322e38aa0102656eb201203432326635656239356363343962656236353134636632343765393635626566ba010134c2010848616e6468656c64ca01124173757320415355535f4149323430315f41d201025347ea014037333031653161323064663738326265383065326533326364396661666232663664393064336232616530633635333330316534333463313062636565373139f00101ca020c52656c69616e6365204a696fd2020457494649ca03203161633462383065636630343738613434323033626638666163363132306635e003c98102e803e9ea01f003af13f803f7068004dff5018804c981029004dff5019804c98102c80403d204402f646174612f6170702f636f6d2e6474732e66726565666972656d61782d507a41556f7a6a524c66416570397a5a4d58374342673d3d2f6c69622f61726d3634e00402ea046038656261336664616639323739306631393265393464313536643533313231327c2f646174612f6170702f636f6d2e6474732e66726565666972656d61782d507a41556f7a6a524c66416570397a5a4d58374342673d3d2f626173652e61706bf00402f804028a050236349a050a32303139313138303437a80503b205094f70656e474c455333b805ff1fc00504e005b15fea050b616e64726f69645f6d6178f2055c4b7173485433444e7967484c4649516c6c79625a77313847492b6753514d764671665063716c7063305774374a6c78356d6f42503034636a33377049466a4b465755723830634a68712b6e74585358494f577762326232305146303df80583e4068206257b226375725f72617465223a6e756c6c2c22737570706f72745f65746332223a747275657d8806019006019a060134a2060134b20600")

def Encrypt_ID(x):
    x = int(x)
    dec = ['80','81','82','83','84','85','86','87','88','89','8a','8b','8c','8d','8e','8f','90','91','92','93','94','95','96','97','98','99','9a','9b','9c','9d','9e','9f','a0','a1','a2','a3','a4','a5','a6','a7','a8','a9','aa','ab','ac','ad','ae','af','b0','b1','b2','b3','b4','b5','b6','b7','b8','b9','ba','bb','bc','bd','be','bf','c0','c1','c2','c3','c4','c5','c6','c7','c8','c9','ca','cb','cc','cd','ce','cf','d0','d1','d2','d3','d4','d5','d6','d7','d8','d9','da','db','dc','dd','de','df','e0','e1','e2','e3','e4','e5','e6','e7','e8','e9','ea','eb','ec','ed','ee','ef','f0','f1','f2','f3','f4','f5','f6','f7','f8','f9','fa','fb','fc','fd','fe','ff']
    xxx = ['1','01','02','03','04','05','06','07','08','09','0a','0b','0c','0d','0e','0f','10','11','12','13','14','15','16','17','18','19','1a','1b','1c','1d','1e','1f','20','21','22','23','24','25','26','27','28','29','2a','2b','2c','2d','2e','2f','30','31','32','33','34','35','36','37','38','39','3a','3b','3c','3d','3e','3f','40','41','42','43','44','45','46','47','48','49','4a','4b','4c','4d','4e','4f','50','51','52','53','54','55','56','57','58','59','5a','5b','5c','5d','5e','5f','60','61','62','63','64','65','66','67','68','69','6a','6b','6c','6d','6e','6f','70','71','72','73','74','75','76','77','78','79','7a','7b','7c','7d','7e','7f']
    x = x / 128
    if x > 128:
        x = x / 128
        if x > 128:
            x = x / 128
            if x > 128:
                x = x / 128
                strx = int(x)
                y = (x - int(strx)) * 128
                stry = str(int(y))
                z = (y - int(stry)) * 128
                strz = str(int(z))
                n = (z - int(strz)) * 128
                strn = str(int(n))
                m = (n - int(strn)) * 128
                return dec[int(m)] + dec[int(n)] + dec[int(z)] + dec[int(y)] + xxx[int(x)]
            else:
                strx = int(x)
                y = (x - int(strx)) * 128
                stry = str(int(y))
                z = (y - int(stry)) * 128
                strz = str(int(z))
                n = (z - int(strz)) * 128
                strn = str(int(n))
                return dec[int(n)] + dec[int(z)] + dec[int(y)] + xxx[int(x)]
        else:
            strx = int(x)
            y = (x - int(strx)) * 128
            stry = str(int(y))
            z = (y - int(stry)) * 128
            strz = str(int(z))
            return dec[int(z)] + dec[int(y)] + xxx[int(x)]
    else:
        strx = int(x)
        y = (x - int(strx)) * 128
        stry = str(int(y))
        return dec[int(y)] + xxx[int(x)]

def encrypt_api(plain_text):
    try:
        plain_text = bytes.fromhex(plain_text)
        key = bytes([89, 103, 38, 116, 99, 37, 68, 69, 117, 104, 54, 37, 90, 99, 94, 56])
        iv = bytes([54, 111, 121, 90, 68, 114, 50, 50, 69, 51, 121, 99, 104, 106, 77, 37])
        cipher = AES.new(key, AES.MODE_CBC, iv)
        return cipher.encrypt(pad(plain_text, AES.block_size)).hex()
    except Exception as e:
        logger.error(f"encrypt_api error: {e}")
        return None

def encrypt_api_v2(plain_text):
    try:
        plain_text = bytes.fromhex(plain_text)
        cipher = AES.new(ENCRYPTION_KEY, AES.MODE_CBC, ENCRYPTION_IV)
        return cipher.encrypt(pad(plain_text, AES.block_size)).hex()
    except Exception as e:
        logger.error(f"encrypt_api_v2 error: {e}")
        return None

def generate_token(uid, password):
    try:
        url = "https://100067.connect.garena.com/oauth/guest/token/grant"
        headers = {"Host":"100067.connect.garena.com","User-Agent":"GarenaMSDK/4.0.19P4(G011A ;Android 9;en;US;)","Content-Type":"application/x-www-form-urlencoded","Accept-Encoding":"gzip, deflate, br","Connection":"close"}
        data = {"uid":uid,"password":password,"response_type":"token","client_type":"2","client_secret":"","client_id":"100067"}
        response = requests.post(url, headers=headers, data=data, timeout=10)
        response.raise_for_status()
        result = response.json()
        if "access_token" not in result or "open_id" not in result:
            return None
        NEW_ACCESS_TOKEN = result['access_token']
        NEW_OPEN_ID = result['open_id']
        OLD_ACCESS_TOKEN = "7301e1a20df782be80e2e32cd9fafb2f6d90d3b2ae0c653301e434c10bcee719"
        OLD_OPEN_ID = "422f5eb95cc49beb6514cf247e965bef"
        modified_data = TEMPLATE_DATA.replace(OLD_OPEN_ID.encode(), NEW_OPEN_ID.encode())
        modified_data = modified_data.replace(OLD_ACCESS_TOKEN.encode(), NEW_ACCESS_TOKEN.encode())
        encrypted_payload = encrypt_api_v2(modified_data.hex())
        if not encrypted_payload:
            return None
        headers2 = {
            'X-Unity-Version':'2018.4.11f1','ReleaseVersion':'OB54','Content-Type':'application/x-www-form-urlencoded','X-GA':'v1 1',
            'Authorization':'Bearer eyJhbGciOiJIUzI1NiIsInN2ciI6IjEiLCJ0eXAiOiJKV1QifQ.eyJhY2NvdW50X2lkIjo5MjgwODkyMDE4LCJuaWNrbmFtZSI6IkJZVEV2R3QwIiwibm90aV9yZWdpb24iOiJNRSIsImxvY2tfcmVnaW9uIjoiTUUiLCJleHRlcm5hbF9pZCI6ImYzNGQyMjg0ZWJkYmFkNTkzNWJjOGI1NTZjMjY0ZmMwIiwiZXh0ZXJuYWxfdHlwZSI6NCwicGxhdF9pZCI6MCwiY2xpZW50X3ZlcnNpb24iOiIxLjEwNS41IiwiZW11bGF0b3Jfc2NvcmUiOjAsImlzX2VtdWxhdG9yIjpmYWxzZSwiY291bnRyeV9jb2RlIjoiRUciLCJleHRlcm5hbF91aWQiOjMyMzQ1NDE1OTEsInJlZ19hdmF0YXIiOjEwMjAwMDAwNSwic291cmNlIjoyLCJsb2NrX3JlZ2lvbl90aW1lIjoxNzE0NjYyMzcyLCJjbGllbnRfdHlwZSI6MSwic2lnbmF0dXJlX21kNSI6IiIsInVzaW5nX3ZlcnNpb24iOjEsInJlbGVhc2VfY2hhbm5lbCI6ImlvcyIsInJlbGVhc2VfdmVyc2lvbiI6Ik9CNDUiLCJleHAiOjE3MjIwNTkxMjF9.yYQZX0GeBMeBtMLhyCjSV0Q3e0jAqhnMZd3XOs6Ldk4',
            'Content-Length':'928','User-Agent':'Dalvik/2.1.0 (Linux; U; Android 7.1.2; ASUS_Z01QD Build/QKQ1.190825.002)',
            'Host':'loginbp.ggwhitehawk.com','Connection':'Keep-Alive','Accept-Encoding':'gzip'
        }
        response2 = requests.post("https://loginbp.ggpolarbear.com/MajorLogin", headers=headers2, data=bytes.fromhex(encrypted_payload), verify=False, timeout=10)
        response2.raise_for_status()
        if len(response2.text) < 10:
            return None
        text = response2.text
        start = text.find("eyJhbGciOiJIUzI1NiIsInN2ciI6IjEiLCJ0eXAiOiJKV1QifQ")
        if start == -1:
            return None
        base64_token = text[start:]
        second_dot = base64_token.find(".", base64_token.find(".") + 1)
        if second_dot == -1:
            return None
        return base64_token[:second_dot + 44]
    except Exception as e:
        logger.error(f"generate_token error: {e}")
        return None

def send_friend_request(target_id, token):
    try:
        url = "https://clientbp.ggpolarbear.com/RequestAddingFriend"
        headers = {
            "Content-Type":"application/x-www-form-urlencoded","X-GA":"v1 1","ReleaseVersion":"OB54",
            "Host":"clientbp.ggpolarbear.com","Accept-Encoding":"gzip, deflate, br",
            "Accept-Language":"en-GB,en-US;q=0.9,en;q=0.8",
            "User-Agent":"Free%20Fire/2019117061 CFNetwork/1399 Darwin/22.1.0",
            "Connection":"keep-alive","Authorization":f"Bearer {token}",
            "X-Unity-Version":"2018.4.11f1","Accept":"*/*"
        }
        id_encrypted = Encrypt_ID(target_id)
        data0 = "08c8b5cfea1810" + id_encrypted + "18012008"
        data = bytes.fromhex(encrypt_api(data0))
        response = requests.post(url, headers=headers, data=data, verify=False, timeout=10)
        return response.status_code == 200
    except Exception as e:
        logger.error(f"send_friend_request error: {e}")
        return False

# ====================== دوال المهام ======================
user_tasks = {}  # {chat_id: {target: {"stop_event": Event, "start_time": float}}}

def spam_worker(uid, password, target_id, stop_event):
    logger.info(f"بدء العمل على الحساب {uid} للهدف {target_id}")
    token = generate_token(uid, password)
    if not token:
        return {"uid": uid, "status": "failed", "sent": 0}
    sent_count = 0
    consecutive_failures = 0
    while not stop_event.is_set():
        success = send_friend_request(target_id, token)
        if success:
            sent_count += 1
            consecutive_failures = 0
        else:
            consecutive_failures += 1
            if consecutive_failures >= 3:
                token = generate_token(uid, password)
                if token:
                    consecutive_failures = 0
                else:
                    break
        time.sleep(0.3)
    return {"uid": uid, "status": "stopped", "sent": sent_count}

def run_spam_for_target(target_id, chat_id, stop_event):
    total_accounts = len(ACCOUNTS)
    results = []
    with ThreadPoolExecutor(max_workers=min(total_accounts, 20)) as executor:
        futures = {}
        for idx, (uid, password) in enumerate(ACCOUNTS.items(), 1):
            if stop_event.is_set():
                break
            future = executor.submit(spam_worker, uid, password, target_id, stop_event)
            futures[future] = uid
            time.sleep(0.1)
        for future in as_completed(futures):
            try:
                results.append(future.result(timeout=30))
            except Exception as e:
                logger.error(f"خطأ في نتيجة: {e}")
    
    total_sent = sum(r.get("sent", 0) for r in results)
    success_count = sum(1 for r in results if r.get("status") == "stopped")
    fail_count = sum(1 for r in results if r.get("status") == "failed")
    
    report = f"""
📊 تقرير السبام للهدف {target_id}
━━━━━━━━━━━━━━━━━━━━━
🎯 الهدف: {target_id}
📤 إجمالي الطلبات: {total_sent}
✅ حسابات ناجحة: {success_count}
❌ حسابات فاشلة: {fail_count}
━━━━━━━━━━━━━━━━━━━━━
"""
    try:
        bot.send_message(chat_id, report)
    except Exception as e:
        logger.error(f"فشل إرسال التقرير: {e}")
    
    # إزالة المهمة من القائمة
    if chat_id in user_tasks and target_id in user_tasks[chat_id]:
        del user_tasks[chat_id][target_id]
        if not user_tasks[chat_id]:
            del user_tasks[chat_id]

# ====================== معالجات الأوامر (للمستخدمين المصرح لهم) ======================

def require_auth(func):
    def wrapper(message):
        if message.chat.type != "private":
            return
        user_id = message.from_user.id
        if not is_user_allowed(user_id):
            bot.reply_to(message, 
                "❌ غير مصرح لك باستخدام هذا البوت.\n"
                "للاشتراك، تواصل مع المطور:\n@LORD1_A"
            )
            return
        return func(message)
    return wrapper

def developer_only(func):
    def wrapper(message):
        if message.chat.type != "private":
            return
        if not is_developer(message.from_user.id):
            bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
            return
        return func(message)
    return wrapper

@bot.message_handler(commands=['start', 'help'])
@require_auth
def handle_start(message):
    user_id = message.from_user.id
    expiry = get_user_expiry(user_id)
    expiry_text = f"تنتهي في {expiry.strftime('%Y-%m-%d %H:%M')}" if expiry else "غير محدد"
    
    text = f"""
🤖 *بوت السبام المتطور (إرسال طلبات صداقة)*

👤 *حسابك:*
• الصلاحية: مفعل ✅
• تنتهي في: {expiry_text}

📌 *الأوامر المتاحة:*
/addtarget UID - إضافة هدف لقائمتك
/removetarget UID - حذف هدف من القائمة
/mytargets - عرض أهدافك الحالية
/startspam - بدء السبام على جميع أهدافك
/stopspam UID - إيقاف السبام لهدف معين
/stopall - إيقاف جميع مهام السبام الخاصة بك
/status - عرض حالة مهامك

👑 *للمطورين فقط:*
/accounts - عدد الحسابات المتاحة
/adduser id أيام - إضافة مستخدم مع صلاحية
/removeuser id - حذف مستخدم
/users - عرض قائمة المستخدمين المصرح لهم
/setexpiry id أيام - تعديل صلاحية مستخدم
/running - عرض جميع المهام النشطة
/stopalltasks - إيقاف جميع المهام

💬 المطور: @LORD1_A
    """
    bot.reply_to(message, text)

@bot.message_handler(commands=['addtarget'])
@require_auth
def handle_addtarget(message):
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /addtarget UID\nمثال: /addtarget 5513136279")
        return
    target = args[1].strip()
    if not target.isdigit():
        bot.reply_to(message, "❌ UID يجب أن يكون أرقاماً.")
        return
    if add_target(message.from_user.id, target):
        bot.reply_to(message, f"✅ تم إضافة الهدف {target} إلى قائمتك.")
    else:
        bot.reply_to(message, f"⚠️ الهدف {target} موجود بالفعل في قائمتك.")

@bot.message_handler(commands=['removetarget'])
@require_auth
def handle_removetarget(message):
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /removetarget UID\nمثال: /removetarget 5513136279")
        return
    target = args[1].strip()
    if remove_target(message.from_user.id, target):
        bot.reply_to(message, f"✅ تم حذف الهدف {target} من قائمتك.")
    else:
        bot.reply_to(message, f"❌ الهدف {target} غير موجود في قائمتك.")

@bot.message_handler(commands=['mytargets'])
@require_auth
def handle_mytargets(message):
    targets = get_user_targets(message.from_user.id)
    if not targets:
        bot.reply_to(message, "📭 لا توجد أهداف في قائمتك.")
        return
    text = "📋 قائمة أهدافك:\n" + "\n".join([f"• {t}" for t in targets])
    bot.reply_to(message, text)

@bot.message_handler(commands=['startspam'])
@require_auth
def handle_startspam(message):
    user_id = message.from_user.id
    chat_id = message.chat.id
    targets = get_user_targets(user_id)
    if not targets:
        bot.reply_to(message, "❌ قائمة أهدافك فارغة. أضف أهدافاً باستخدام /addtarget")
        return
    if not ACCOUNTS:
        bot.reply_to(message, "❌ لا توجد حسابات للسبام.")
        return
    
    # تهيئة قائمة المهام للمستخدم
    if chat_id not in user_tasks:
        user_tasks[chat_id] = {}
    
    # الأهداف غير النشطة
    active_targets = list(user_tasks[chat_id].keys())
    targets_to_start = [t for t in targets if t not in active_targets]
    if not targets_to_start:
        bot.reply_to(message, "⚠️ جميع أهدافك قيد التشغيل بالفعل.")
        return
    
    for target in targets_to_start:
        stop_event = threading.Event()
        thread = threading.Thread(target=run_spam_for_target, args=(target, chat_id, stop_event), daemon=True)
        user_tasks[chat_id][target] = {"stop_event": stop_event, "start_time": time.time()}
        thread.start()
        time.sleep(0.3)
    
    bot.reply_to(message, f"🚀 تم بدء السبام للأهداف: {', '.join(targets_to_start)}\n✅ عدد المهام: {len(targets_to_start)}")

@bot.message_handler(commands=['stopspam'])
@require_auth
def handle_stopspam(message):
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /stopspam UID\nمثال: /stopspam 5513136279")
        return
    target = args[1].strip()
    chat_id = message.chat.id
    if chat_id not in user_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة لديك.")
        return
    if target not in user_tasks[chat_id]:
        bot.reply_to(message, f"❌ لا توجد مهمة نشطة للهدف {target}.")
        return
    user_tasks[chat_id][target]["stop_event"].set()
    bot.reply_to(message, f"⏳ جاري إيقاف السبام للهدف {target}... سيتم إرسال التقرير عند الانتهاء.")

@bot.message_handler(commands=['stopall'])
@require_auth
def handle_stopall(message):
    chat_id = message.chat.id
    if chat_id not in user_tasks or not user_tasks[chat_id]:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة لديك.")
        return
    count = len(user_tasks[chat_id])
    for info in user_tasks[chat_id].values():
        info["stop_event"].set()
    bot.reply_to(message, f"⏳ جاري إيقاف جميع مهامك ({count} مهمة)... سيتم إرسال التقارير عند الانتهاء.")

@bot.message_handler(commands=['status'])
@require_auth
def handle_status(message):
    chat_id = message.chat.id
    if chat_id not in user_tasks or not user_tasks[chat_id]:
        bot.reply_to(message, "🔴 لا توجد مهام نشطة.")
        return
    text = "🟢 مهامك النشطة:\n━━━━━━━━━━━━━━━━━━━━━\n"
    for target, info in user_tasks[chat_id].items():
        elapsed = int(time.time() - info["start_time"])
        text += f"• الهدف: {target}\n  ⏱️ المدة: {elapsed} ثانية\n"
    bot.reply_to(message, text)

# ====================== أوامر المطورين ======================
@bot.message_handler(commands=['accounts'])
@developer_only
def handle_accounts(message):
    bot.reply_to(message, f"📋 عدد الحسابات المتاحة: {len(ACCOUNTS)}")

@bot.message_handler(commands=['adduser'])
@developer_only
def handle_adduser(message):
    args = message.text.split()
    if len(args) != 3:
        bot.reply_to(message, "⚠️ /adduser user_id أيام\nمثال: /adduser 123456789 30")
        return
    try:
        user_id = int(args[1])
        days = int(args[2])
        if days <= 0:
            raise ValueError
    except:
        bot.reply_to(message, "❌ أدخل معرف المستخدم (رقم) وعدد الأيام (رقم موجب).")
        return
    add_user(user_id, days)
    bot.reply_to(message, f"✅ تم إضافة المستخدم {user_id} لمدة {days} يوم.")

@bot.message_handler(commands=['removeuser'])
@developer_only
def handle_removeuser(message):
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /removeuser user_id")
        return
    try:
        user_id = int(args[1])
    except:
        bot.reply_to(message, "❌ المعرف يجب أن يكون رقماً.")
        return
    if remove_user(user_id):
        bot.reply_to(message, f"✅ تم حذف المستخدم {user_id}.")
    else:
        bot.reply_to(message, f"❌ المستخدم {user_id} غير موجود.")

@bot.message_handler(commands=['setexpiry'])
@developer_only
def handle_setexpiry(message):
    args = message.text.split()
    if len(args) != 3:
        bot.reply_to(message, "⚠️ /setexpiry user_id أيام\nمثال: /setexpiry 123456789 15")
        return
    try:
        user_id = int(args[1])
        days = int(args[2])
        if days <= 0:
            raise ValueError
    except:
        bot.reply_to(message, "❌ أدخل معرف المستخدم (رقم) وعدد الأيام (رقم موجب).")
        return
    if set_user_expiry(user_id, days):
        bot.reply_to(message, f"✅ تم تعديل صلاحية المستخدم {user_id} إلى {days} يوم.")
    else:
        bot.reply_to(message, f"❌ المستخدم {user_id} غير موجود.")

@bot.message_handler(commands=['users'])
@developer_only
def handle_users(message):
    if not USERS:
        bot.reply_to(message, "📭 لا يوجد مستخدمين مسجلين.")
        return
    text = "📋 قائمة المستخدمين المصرح لهم:\n━━━━━━━━━━━━━━━━━━━━━\n"
    for uid, info in USERS.items():
        expiry = datetime.fromtimestamp(info["expiry"])
        remaining = expiry - datetime.now()
        days = remaining.days
        status = "✅ مفعل" if days > 0 else "❌ منتهي"
        text += f"• ID: {uid} - {status} (متبقي {days} يوم)\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['running'])
@developer_only
def handle_running_all(message):
    if not user_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة.")
        return
    text = "🔄 جميع المهام النشطة:\n━━━━━━━━━━━━━━━━━━━━━\n"
    for chat_id, tasks in user_tasks.items():
        text += f"👤 مستخدم: {chat_id}\n"
        for target, info in tasks.items():
            elapsed = int(time.time() - info["start_time"])
            text += f"  • هدف: {target} - المدة: {elapsed} ثانية\n"
        text += "\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['stopalltasks'])
@developer_only
def handle_stop_all_tasks(message):
    if not user_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة.")
        return
    count = 0
    for chat_id, tasks in user_tasks.items():
        for info in tasks.values():
            info["stop_event"].set()
            count += 1
    bot.reply_to(message, f"⏳ جاري إيقاف جميع المهام ({count} مهمة)... سيتم إرسال التقارير عند الانتهاء.")

# ====================== معالج الرسائل غير المعروفة ======================
@bot.message_handler(func=lambda message: True)
def fallback(message):
    if message.chat.type != "private":
        return
    bot.reply_to(message, "❓ أمر غير معروف. استخدم /help لعرض الأوامر.")

# ====================== التشغيل ======================
if __name__ == "__main__":
    logger.info("🚀 تشغيل البوت (نظام اشتراك + إدارة أهداف)")
    logger.info(f"👑 المطورين: {DEVELOPER_IDS}")
    logger.info(f"📋 عدد الحسابات: {len(ACCOUNTS)}")
    logger.info(f"👥 المستخدمين المصرح لهم: {len(USERS)}")
    
    try:
        for dev in DEVELOPER_IDS:
            bot.send_message(dev, "🤖 تم تشغيل البوت بنجاح ✅\nيعمل في الخاص فقط.")
    except:
        pass
    
    while True:
        try:
            bot.polling(non_stop=True, timeout=60, long_polling_timeout=60)
        except Exception as e:
            logger.error(f"⚠️ خطأ في polling: {e}")
            time.sleep(5)
