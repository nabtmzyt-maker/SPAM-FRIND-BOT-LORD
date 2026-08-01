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
DEVELOPER_IDS = [6129372969]

# ====================== إعداد Proxy (اختياري) ======================
# اتركه فارغاً إذا لم تستخدم Proxy
PROXY = None  # مثال: {"https": "http://proxy_ip:port"}

bot = telebot.TeleBot(BOT_TOKEN)
if PROXY:
    telebot.apihelper.proxy = PROXY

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
USERS = load_json(USERS_FILE)

# ====================== دوال المستخدمين ======================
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

# ====================== دوال التشفير (نفس السابق) ======================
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
running_tasks = {}
stop_flags = {}
task_stats = {}
running_tasks_info = {}

def spam_worker(uid, password, target_id, chat_id, account_index, total_accounts):
    logger.info(f"بدء العمل على الحساب {uid} ({account_index}/{total_accounts})")
    token = generate_token(uid, password)
    if not token:
        return {"uid": uid, "status": "failed", "sent": 0}
    sent_count = 0
    consecutive_failures = 0
    while not stop_flags.get(chat_id, False):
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

def run_spam_task(target_id, chat_id):
    logger.info(f"🚀 بدء مهمة الإرسال للهدف {target_id} في المحادثة {chat_id}")
    stop_flags[chat_id] = False
    running_tasks_info[chat_id] = {"target": target_id, "start_time": time.time()}
    
    total_accounts = len(ACCOUNTS)
    results = []
    with ThreadPoolExecutor(max_workers=min(total_accounts, 20)) as executor:
        futures = {}
        for idx, (uid, password) in enumerate(ACCOUNTS.items(), 1):
            if stop_flags.get(chat_id, False):
                break
            future = executor.submit(spam_worker, uid, password, target_id, chat_id, idx, total_accounts)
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
    report = {
        "status": "finished",
        "target": target_id,
        "total_sent": total_sent,
        "success_accounts": success_count,
        "failed_accounts": fail_count,
        "details": results
    }
    task_stats[chat_id] = report
    send_report(chat_id, report)
    
    if chat_id in running_tasks:
        del running_tasks[chat_id]
    if chat_id in stop_flags:
        del stop_flags[chat_id]
    if chat_id in running_tasks_info:
        del running_tasks_info[chat_id]

def send_report(chat_id, report):
    try:
        total_sent = report.get("total_sent", 0)
        success = report.get("success_accounts", 0)
        failed = report.get("failed_accounts", 0)
        target = report.get("target", "غير معروف")
        message = f"""
📊 *تقرير المهمة*
━━━━━━━━━━━━━━━━━━━━━
🎯 الهدف: `{target}`
📤 إجمالي الطلبات: *{total_sent}*
✅ حسابات ناجحة: *{success}*
❌ حسابات فاشلة: *{failed}*
━━━━━━━━━━━━━━━━━━━━━
"""
        bot.send_message(chat_id, message, parse_mode="Markdown")
    except Exception as e:
        logger.error(f"send_report error: {e}")

# ====================== معالجات الأوامر ======================

@bot.message_handler(commands=['start', 'help'])
def handle_start(message):
    if message.chat.type != "private":
        return
    
    user_id = message.from_user.id
    allowed = is_user_allowed(user_id)
    expiry = get_user_expiry(user_id)
    
    # ✅ تم إزالة جميع علامات Markdown غير المغلقة، واستخدام نص عادي مع بعض الرموز البسيطة
    text = f"""
🤖 بوت إرسال طلبات الصداقة المتطور

👤 حسابك:
• الحالة: {'✅ مفعل' if allowed else '❌ غير مفعل'}
• الصلاحية: {'دائمة (مطور)' if is_developer(user_id) else (f'تنتهي في {expiry.strftime("%Y-%m-%d %H:%M")}' if expiry else 'غير مشترك')}

📌 الأوامر المتاحة:
/spam (UID) - بدء إرسال الطلبات
/stop - إيقاف مهمتك الحالية
/status - عرض حالة مهمتك
/myinfo - معلومات صلاحيتك

👑 للمطورين فقط:
/accounts - عدد الحسابات
/adduser (UID) (أيام) - إضافة مستخدم
/removeuser (UID) - حذف مستخدم
/users - قائمة المستخدمين
/running - عرض المهام النشطة
/stopall - إيقاف جميع المهام

💬 المطور: @LORD1_A
    """
    try:
        # ✅ إرسال بدون parse_mode لتجنب أخطاء Markdown
        bot.reply_to(message, text)
    except Exception as e:
        logger.error(f"handle_start error: {e}")

@bot.message_handler(commands=['spam'])
def handle_spam(message):
    if message.chat.type != "private":
        return
    user_id = message.from_user.id
    if not is_user_allowed(user_id):
        bot.reply_to(message, "❌ غير مصرح لك. تواصل مع المطور @LORD1_A")
        return
    
    chat_id = message.chat.id
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /spam (UID)\nمثال: /spam 5513136279")
        return
    target = args[1].strip()
    if not target.isdigit():
        bot.reply_to(message, "❌ UID يجب أن يكون أرقاماً.")
        return
    if chat_id in running_tasks:
        bot.reply_to(message, "⚠️ توجد مهمة قيد التشغيل. استخدم /stop أولاً.")
        return
    if not ACCOUNTS:
        bot.reply_to(message, "❌ لا توجد حسابات.")
        return
    bot.reply_to(message, f"🚀 بدء الإرسال للهدف {target}...")
    t = threading.Thread(target=run_spam_task, args=(target, chat_id), daemon=True)
    running_tasks[chat_id] = t
    t.start()

@bot.message_handler(commands=['stop'])
def handle_stop(message):
    if message.chat.type != "private":
        return
    user_id = message.from_user.id
    if not is_user_allowed(user_id):
        bot.reply_to(message, "❌ غير مصرح لك.")
        return
    
    chat_id = message.chat.id
    if chat_id not in running_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهمة قيد التشغيل.")
        return
    stop_flags[chat_id] = True
    bot.reply_to(message, "⏳ جاري إيقاف المهمة... سيتم إرسال التقرير عند الانتهاء.")

@bot.message_handler(commands=['status'])
def handle_status(message):
    if message.chat.type != "private":
        return
    user_id = message.from_user.id
    if not is_user_allowed(user_id):
        bot.reply_to(message, "❌ غير مصرح لك.")
        return
    chat_id = message.chat.id
    if chat_id in running_tasks:
        info = running_tasks_info.get(chat_id, {})
        target = info.get("target", "???")
        elapsed = int(time.time() - info.get("start_time", time.time()))
        text = f"🟢 المهمة قيد التشغيل\n🎯 الهدف: {target}\n⏱️ المدة: {elapsed} ثانية"
    else:
        text = "🔴 المهمة متوقفة"
    if chat_id in task_stats:
        s = task_stats[chat_id]
        text += f"\n\n📊 آخر مهمة:\n🎯 الهدف: {s.get('target')}\n📤 أرسل: {s.get('total_sent', 0)} طلب\n✅ نجاح: {s.get('success_accounts', 0)} حساب\n❌ فشل: {s.get('failed_accounts', 0)} حساب"
    bot.reply_to(message, text)

@bot.message_handler(commands=['myinfo'])
def handle_myinfo(message):
    if message.chat.type != "private":
        return
    user_id = message.from_user.id
    allowed = is_user_allowed(user_id)
    expiry = get_user_expiry(user_id)
    text = f"👤 معلوماتك\n🆔 {user_id}\n✅ الحالة: {'مفعل' if allowed else 'غير مفعل'}"
    if is_developer(user_id):
        text += "\n👑 مطور - صلاحية دائمة"
    elif expiry:
        remaining = expiry - datetime.now()
        text += f"\n⏳ تنتهي: {expiry.strftime('%Y-%m-%d %H:%M')}\n📅 متبقي: {remaining.days} يوم"
    else:
        text += "\n❌ غير مشترك - تواصل مع المطور @LORD1_A"
    bot.reply_to(message, text)

# ====================== أوامر المطورين ======================
@bot.message_handler(commands=['accounts'])
def handle_accounts(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    bot.reply_to(message, f"📋 عدد الحسابات: {len(ACCOUNTS)}")

@bot.message_handler(commands=['adduser'])
def handle_adduser(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    args = message.text.split()
    if len(args) != 3:
        bot.reply_to(message, "⚠️ /adduser (user_id) (أيام)")
        return
    try:
        user_id = int(args[1])
        days = int(args[2])
        if days <= 0: raise ValueError
    except:
        bot.reply_to(message, "❌ أدخل معرف (رقم) وأيام (رقم موجب).")
        return
    add_user(user_id, days)
    bot.reply_to(message, f"✅ تم إضافة المستخدم {user_id} لمدة {days} يوم.")

@bot.message_handler(commands=['removeuser'])
def handle_removeuser(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    args = message.text.split()
    if len(args) != 2:
        bot.reply_to(message, "⚠️ /removeuser (user_id)")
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

@bot.message_handler(commands=['users'])
def handle_users(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    if not USERS:
        bot.reply_to(message, "📭 لا يوجد مستخدمين.")
        return
    text = "📋 قائمة المستخدمين المصرح لهم\n━━━━━━━━━━━━━━━━━━━━━\n"
    for uid, info in USERS.items():
        expiry = datetime.fromtimestamp(info["expiry"])
        remaining = expiry - datetime.now()
        days = remaining.days
        status = "✅ مفعل" if days > 0 else "❌ منتهي"
        text += f"• {uid} - {status} (متبقي {days} يوم)\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['running'])
def handle_running(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    if not running_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة حالياً.")
        return
    text = "🔄 المهام النشطة:\n━━━━━━━━━━━━━━━━━━━━━\n"
    for chat_id, info in running_tasks_info.items():
        target = info.get("target", "???")
        start = info.get("start_time", 0)
        elapsed = int(time.time() - start)
        text += f"• المحادثة: {chat_id}\n  🎯 الهدف: {target}\n  ⏱️ المدة: {elapsed} ثانية\n\n"
    bot.reply_to(message, text)

@bot.message_handler(commands=['stopall'])
def handle_stopall(message):
    if message.chat.type != "private":
        return
    if not is_developer(message.from_user.id):
        bot.reply_to(message, "❌ هذا الأمر للمطورين فقط.")
        return
    if not running_tasks:
        bot.reply_to(message, "ℹ️ لا توجد مهام نشطة.")
        return
    count = len(running_tasks)
    for chat_id in list(running_tasks.keys()):
        stop_flags[chat_id] = True
    bot.reply_to(message, f"⏳ جاري إيقاف جميع المهام ({count} مهمة)... سيتم إرسال التقارير عند الانتهاء.")

# ====================== معالج الرسائل غير المعروفة ======================
@bot.message_handler(func=lambda message: True)
def fallback(message):
    if message.chat.type != "private":
        return
    bot.reply_to(message, "❓ أمر غير معروف. استخدم /help لعرض الأوامر.")

# ====================== التشغيل ======================
if __name__ == "__main__":
    logger.info("🚀 تشغيل البوت (خاص فقط)")
    logger.info(f"👑 المطورين: {DEVELOPER_IDS}")
    logger.info(f"📋 عدد الحسابات: {len(ACCOUNTS)}")
    logger.info(f"👥 المستخدمين المصرح لهم: {len(USERS)}")
    
    try:
        for dev in DEVELOPER_IDS:
            bot.send_message(dev, "🤖 تم تشغيل البوت المتطور بنجاح ✅\nيعمل في الخاص فقط.")
    except:
        pass
    
    # ✅ استخدام polling مع إعادة محاولة تلقائية وتجنب Infinity polling الذي قد يتوقف
    while True:
        try:
            logger.info("🔄 بدء Polling...")
            bot.polling(non_stop=True, timeout=60, long_polling_timeout=60)
        except Exception as e:
            logger.error(f"⚠️ خطأ في polling: {e}")
            logger.info("⏳ إعادة المحاولة بعد 5 ثوان...")
            time.sleep(5)
