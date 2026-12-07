import os, sqlite3, logging
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, LabeledPrice, ReplyKeyboardMarkup
from telegram.ext import Application, CommandHandler, CallbackQueryHandler, MessageHandler, PreCheckoutQueryHandler, filters, ContextTypes

TOKEN=os.getenv("BOT_TOKEN","").strip()
ADMIN_ID=int(os.getenv("ADMIN_ID","0"))
NAGAD_NUMBER=os.getenv("NAGAD_NUMBER","01955334797").strip()
DB="store.db"
logging.basicConfig(level=logging.INFO)

def db():
    c=sqlite3.connect(DB); c.row_factory=sqlite3.Row
    c.execute("""CREATE TABLE IF NOT EXISTS managers (user_id INTEGER PRIMARY KEY)""")
    c.execute("""CREATE TABLE IF NOT EXISTS manager_permissions (user_id INTEGER, perm TEXT, enabled INTEGER DEFAULT 0, PRIMARY KEY(user_id,perm))""")
    c.execute("""CREATE TABLE IF NOT EXISTS files (id INTEGER PRIMARY KEY AUTOINCREMENT, manager_id INTEGER, uploader_name TEXT, uploader_username TEXT, photo TEXT, title TEXT, description TEXT, file_id TEXT, file_name TEXT, bdt INTEGER, stars INTEGER, active INTEGER DEFAULT 1)""")
    # Add uploader fields to older databases, if needed
    cols={row[1] for row in c.execute("PRAGMA table_info(files)")}
    if "uploader_name" not in cols: c.execute("ALTER TABLE files ADD COLUMN uploader_name TEXT")
    if "uploader_username" not in cols: c.execute("ALTER TABLE files ADD COLUMN uploader_username TEXT")
    c.execute("""CREATE TABLE IF NOT EXISTS orders (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, file_id INTEGER, method TEXT, status TEXT DEFAULT 'pending', payload TEXT)""")
    c.execute("""CREATE TABLE IF NOT EXISTS drafts (user_id INTEGER PRIMARY KEY, step TEXT, photo TEXT, title TEXT, description TEXT, file_id TEXT, file_name TEXT, bdt INTEGER, stars INTEGER, credits INTEGER)""")
    c.execute("""CREATE TABLE IF NOT EXISTS users (user_id INTEGER PRIMARY KEY, username TEXT, name TEXT, credits INTEGER DEFAULT 0, referred_by INTEGER, referral_paid INTEGER DEFAULT 0)""")
    c.execute("""CREATE TABLE IF NOT EXISTS redeem (code TEXT PRIMARY KEY, reward INTEGER, max_uses INTEGER, uses INTEGER DEFAULT 0, active INTEGER DEFAULT 1)""")
    c.execute("""CREATE TABLE IF NOT EXISTS redeem_used (code TEXT, user_id INTEGER, PRIMARY KEY(code,user_id))""")
    c.execute("""CREATE TABLE IF NOT EXISTS promo_requests (id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, channel_name TEXT, channel_link TEXT, promo_text TEXT, status TEXT DEFAULT 'pending')""")
    # migrate old databases
    for table, col, definition in [("drafts","credits","INTEGER DEFAULT 0"),("files","credit_price","INTEGER DEFAULT 0")]:
        cols={row[1] for row in c.execute(f"PRAGMA table_info({table})")}
        if col not in cols: c.execute(f"ALTER TABLE {table} ADD COLUMN {col} {definition}")
    c.commit(); return c

def is_manager(uid):
    c=db(); ok=uid==ADMIN_ID or c.execute("SELECT 1 FROM managers WHERE user_id=?",(uid,)).fetchone(); c.close(); return bool(ok)

PERMS={"upload":"📤 Upload File","gift":"🎁 Gift Credits","redeem":"🎟 Create Redeem"}
def has_perm(uid,perm):
    if uid==ADMIN_ID: return True
    c=db(); row=c.execute("SELECT enabled FROM manager_permissions WHERE user_id=? AND perm=?",(uid,perm)).fetchone(); c.close(); return bool(row and row["enabled"])

def home(uid=None):
    rows=[["🛍️ Browse Files","📦 My Purchases"],["💳 My Credits","🎁 Redeem Code"],["👥 Referral","📢 Channel Promotion"]]
    if uid is not None and is_manager(uid):
        rows.append(["⚙️ Manager/Admin Panel"])
    return ReplyKeyboardMarkup(rows,resize_keyboard=True,persistent=True)

async def menu_text(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; txt=(update.message.text or "").strip()
    if txt=="🛍️ Browse Files":
        await update.message.reply_text("📁 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓\nBrowse available files:",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton("🛍️ Open Catalog",callback_data="catalog")]])); return
    if txt=="📦 My Purchases":
        c=db(); rows=c.execute("SELECT o.id,o.status,f.title FROM orders o JOIN files f ON o.file_id=f.id WHERE o.user_id=? ORDER BY o.id DESC",(uid,)).fetchall(); c.close()
        await update.message.reply_text("No purchase requests yet." if not rows else "\n".join(f"#{r['id']} • {r['title']} • {r['status']}" for r in rows)); return
    if txt=="💳 My Credits":
        c=db(); row=c.execute("SELECT credits FROM users WHERE user_id=?",(uid,)).fetchone(); c.close(); await update.message.reply_text(f"💳 Your Credits: {row['credits'] if row else 0}"); return
    if txt=="🎁 Redeem Code":
        context.user_data["redeem_input"]=True; await update.message.reply_text("Send your redeem code:"); return
    if txt=="👥 Referral":
        await update.message.reply_text(f"👥 Referral link:\nhttps://t.me/{context.bot.username}?start={uid}\n\nInvite friends: referrer gets 10 credits, new user gets 5 (one-time).\nChannel Promotion Task: 3 new referrals unlock promotion submission."); return
    if txt=="📢 Channel Promotion":
        c=db(); count=c.execute("SELECT COUNT(*) FROM users WHERE referred_by=?",(uid,)).fetchone()[0]; c.close()
        if count<3:
            await update.message.reply_text(f"📢 CHANNEL PROMOTION TASK\n\n👥 Invite 3 members to the bot using your referral link.\nProgress: {count}/3 joined\n\n🔗 Your link: https://t.me/{context.bot.username}?start={uid}\n\nAfter 3 valid new users join, you can submit your channel promotion.")
        else:
            context.user_data["promo_submit"]=1; await update.message.reply_text("✅ Task complete (3/3)! Send your channel name.")
        return
    if txt=="⚙️ Manager/Admin Panel" and is_manager(uid):
        buttons=[[InlineKeyboardButton("📤 Upload File",callback_data="upload")]] if has_perm(uid,"upload") else []
        if uid==ADMIN_ID: buttons += [[InlineKeyboardButton("➕ Add Manager",callback_data="addmanager"),InlineKeyboardButton("➖ Remove Manager",callback_data="remmanager")],[InlineKeyboardButton("🎁 Gift Credits",callback_data="giftcredits"),InlineKeyboardButton("🎟 Create Redeem",callback_data="createredeem")],[InlineKeyboardButton("👮 Manager Permissions",callback_data="managerperms")]]
        await update.message.reply_text("⚙️ 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓 — ADMIN PANEL\n👨‍💻 Owner: ARX ANAMUL",reply_markup=InlineKeyboardMarkup(buttons)); return


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    u=update.effective_user; c=db(); c.execute("INSERT OR IGNORE INTO users(user_id,username,name) VALUES(?,?,?)",(u.id,u.username,u.full_name)); c.execute("UPDATE users SET username=?,name=? WHERE user_id=?",(u.username,u.full_name,u.id)); c.commit(); c.close()
    if context.args:
        try:
            ref=int(context.args[0]);
            if ref!=u.id:
                c=db(); me=c.execute("SELECT referred_by,referral_paid FROM users WHERE user_id=?",(u.id,)).fetchone(); c.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)",(ref,))
                if me and not me["referred_by"] and not me["referral_paid"]:
                    c.execute("UPDATE users SET referred_by=? WHERE user_id=?",(ref,u.id)); c.execute("UPDATE users SET credits=credits+10 WHERE user_id=?",(ref,)); c.execute("UPDATE users SET credits=credits+5,referral_paid=1 WHERE user_id=?",(u.id,));
                    try: await context.bot.send_message(ref,"🎉 Referral joined! +10 credits.")
                    except: pass
                c.commit(); c.close()
        except (ValueError,TypeError): pass
    kb=home(u.id)
    await update.message.reply_text("📁 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓\n👨‍💻 Owner: ARX ANAMUL\n\nChoose an option:",reply_markup=kb)

async def panel(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if not is_manager(uid):
        await update.message.reply_text("⛔ Manager/Admin only."); return
    buttons=[[InlineKeyboardButton("📤 Upload File",callback_data="upload")]] if has_perm(uid,"upload") else []
    if uid==ADMIN_ID:
        buttons += [[InlineKeyboardButton("➕ Add Manager",callback_data="addmanager"),InlineKeyboardButton("➖ Remove Manager",callback_data="remmanager")],
                    [InlineKeyboardButton("🎁 Gift Credits",callback_data="giftcredits"),InlineKeyboardButton("🎟 Create Redeem",callback_data="createredeem")],
                    [InlineKeyboardButton("👮 Manager Permissions",callback_data="managerperms")]]
    await update.message.reply_text("⚙️ 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓 — ADMIN PANEL\n👨‍💻 Owner: ARX ANAMUL",reply_markup=InlineKeyboardMarkup(buttons))

async def catalog(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query
    c=db(); rows=c.execute("SELECT * FROM files WHERE active=1 ORDER BY id DESC").fetchall(); c.close()
    if not rows: await q.message.reply_text("📁 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓\nThe file catalog is currently empty."); return
    for r in rows:
        kb=InlineKeyboardMarkup([[InlineKeyboardButton(f"🛒 Buy ৳{r['bdt']}",callback_data=f"buybdt:{r['id']}"),
                                  InlineKeyboardButton(f"⭐ {r['stars']} Stars",callback_data=f"buystars:{r['id']}")], [InlineKeyboardButton(f"💳 Buy {r['credit_price']} Credits",callback_data=f"buycredits:{r['id']}")]])
        text=f"📁 {r['title']}\n\n{r['description']}\n\n👤 Uploaded by: {r['uploader_name'] or 'Unknown'} (@{r['uploader_username'] or 'no username'})\n\n💰 ৳{r['bdt']} | ⭐ {r['stars']} | 💳 {r['credit_price']} Credits"
        if r['photo']:
            await q.message.reply_photo(r['photo'],caption=text,reply_markup=kb)
        else: await q.message.reply_text(text,reply_markup=kb)

async def begin_upload(q, uid):
    c=db(); c.execute("INSERT OR REPLACE INTO drafts(user_id,step) VALUES(?,?)",(uid,"photo")); c.commit(); c.close()
    await q.message.reply_text("Upload cover photo for this file (send a photo).")

async def callbacks(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.callback_query; await q.answer(); uid=q.from_user.id; data=q.data
    if data=="catalog": await catalog(update,context); return
    if data=="panel":
        if is_manager(uid):
            buttons=[[InlineKeyboardButton("📤 Upload File",callback_data="upload")]] if has_perm(uid,"upload") else []
            if uid==ADMIN_ID: buttons += [[InlineKeyboardButton("➕ Add Manager",callback_data="addmanager"),InlineKeyboardButton("➖ Remove Manager",callback_data="remmanager")],[InlineKeyboardButton("🎁 Gift Credits",callback_data="giftcredits"),InlineKeyboardButton("🎟 Create Redeem",callback_data="createredeem")],[InlineKeyboardButton("👮 Manager Permissions",callback_data="managerperms")]]
            await q.message.reply_text("⚙️ 𝐓𝐇𝐄 𝐅𝐈𝐋𝐄 𝐁𝐎𝐓 — ADMIN PANEL\n👨‍💻 Owner: ARX ANAMUL",reply_markup=InlineKeyboardMarkup(buttons))
        else: await q.message.reply_text("⛔ Manager/Admin only.")
        return
    if data=="managerperms":
        if uid!=ADMIN_ID: await q.message.reply_text("Admin only."); return
        c=db(); managers=c.execute("SELECT user_id FROM managers ORDER BY user_id").fetchall(); c.close()
        if not managers: await q.message.reply_text("No managers added yet."); return
        await q.message.reply_text("Choose manager to edit permissions:",reply_markup=InlineKeyboardMarkup([[InlineKeyboardButton(str(m["user_id"]),callback_data="permmanager:" + str(m["user_id"]))] for m in managers])); return
    if data.startswith("permmanager:"):
        if uid!=ADMIN_ID: await q.message.reply_text("Admin only."); return
        target=int(data.split(":",1)[1]); c=db(); enabled={r["perm"]:r["enabled"] for r in c.execute("SELECT perm,enabled FROM manager_permissions WHERE user_id=?",(target,)).fetchall()}; c.close()
        buttons=[[InlineKeyboardButton(("🟢 " if enabled.get(k,0) else "🔴 ")+v,callback_data=f"permtoggle:{target}:{k}")] for k,v in PERMS.items()]
        buttons.append([InlineKeyboardButton("⬅️ Back",callback_data="managerperms")])
        await q.message.reply_text(f"Permission controls for Manager {target} (tap to toggle):",reply_markup=InlineKeyboardMarkup(buttons)); return
    if data.startswith("permtoggle:"):
        if uid!=ADMIN_ID: await q.message.reply_text("Admin only."); return
        _,target,perm=data.split(":"); target=int(target)
        if perm not in PERMS: return
        c=db(); row=c.execute("SELECT enabled FROM manager_permissions WHERE user_id=? AND perm=?",(target,perm)).fetchone(); new=0 if row and row["enabled"] else 1
        c.execute("INSERT INTO manager_permissions(user_id,perm,enabled) VALUES(?,?,?) ON CONFLICT(user_id,perm) DO UPDATE SET enabled=excluded.enabled",(target,perm,new)); c.commit(); c.close()
        enabled={k:has_perm(target,k) for k in PERMS}; buttons=[[InlineKeyboardButton(("🟢 " if enabled[k] else "🔴 ")+v,callback_data=f"permtoggle:{target}:{k}")] for k,v in PERMS.items()]
        buttons.append([InlineKeyboardButton("⬅️ Back",callback_data="managerperms")]); await q.message.edit_reply_markup(reply_markup=InlineKeyboardMarkup(buttons)); return
    if data=="upload":
        if is_manager(uid) and has_perm(uid,"upload"): await begin_upload(q,uid)
        else: await q.message.reply_text("Manager/Admin only.")
        return
    if data in ("addmanager","remmanager"):
        if uid!=ADMIN_ID: await q.message.reply_text("Admin only."); return
        context.user_data["manager_action"]="add" if data=="addmanager" else "remove"
        await q.message.reply_text("Send the Telegram numeric user ID."); return
    if data=="credits":
        c=db(); row=c.execute("SELECT credits FROM users WHERE user_id=?",(uid,)).fetchone(); c.close(); await q.message.reply_text(f"💳 Your Credits: {row['credits'] if row else 0}"); return
    if data=="referral":
        await q.message.reply_text(f"👥 Referral link:\nhttps://t.me/{context.bot.username}?start={uid}\n\nInvite friends: referrer gets 10 credits, new user gets 5 (one-time).\nChannel Promotion Task: 3 new referrals unlock promotion submission.",); return
    if data=="redeem":
        context.user_data["redeem_input"]=True; await q.message.reply_text("Send your redeem code:"); return
    if data=="giftcredits" and (uid==ADMIN_ID or has_perm(uid,"gift")):
        context.user_data["admin_input"]="gift"; await q.message.reply_text("Send: USER_ID AMOUNT (example: 123456789 50)"); return
    if data=="createredeem" and (uid==ADMIN_ID or has_perm(uid,"redeem")):
        context.user_data["admin_input"]="redeem_create"; await q.message.reply_text("Send: CODE REWARD USER_LIMIT (example: GIFT50 50 20)"); return
    if data.startswith("buycredits:"):
        fid=int(data.split(":")[1]); c=db(); f=c.execute("SELECT * FROM files WHERE id=? AND active=1",(fid,)).fetchone(); u=c.execute("SELECT credits FROM users WHERE user_id=?",(uid,)).fetchone()
        if not f: c.close(); await q.message.reply_text("File unavailable."); return
        bal=u["credits"] if u else 0
        if bal<f["credit_price"]: c.close(); await q.message.reply_text(f"Not enough credits. Required: {f['credit_price']} | Balance: {bal}"); return
        c.execute("UPDATE users SET credits=credits-? WHERE user_id=?",(f["credit_price"],uid)); c.execute("INSERT INTO orders(user_id,file_id,method,status) VALUES(?,?,?,?)",(uid,fid,"Credits","paid")); c.commit(); c.close()
        try: await context.bot.send_document(uid,f["file_id"],caption=f"✅ Purchase complete: {f['title']}")
        except: await q.message.reply_text("Credits charged; delivery failed. Contact admin.")
        if ADMIN_ID: await context.bot.send_message(ADMIN_ID,f"💳 CREDIT SALE\nBuyer: {q.from_user.full_name} (@{q.from_user.username or 'no username'}) / {uid}\nFile: {f['title']}\nCredits: {f['credit_price']}")
        return
    if data.startswith("buybdt:"):
        if not NAGAD_NUMBER:
            await q.message.reply_text("⚠️ Nagad payment is not configured yet. Please contact the admin."); return
        fid=int(data.split(":")[1]); c=db(); r=c.execute("SELECT * FROM files WHERE id=? AND active=1",(fid,)).fetchone()
        if not r: c.close(); await q.message.reply_text("File unavailable."); return
        c.execute("INSERT INTO orders(user_id,file_id,method,status) VALUES(?,?,?,?)",(uid,fid,"BDT","pending")); oid=c.execute("SELECT last_insert_rowid()").fetchone()[0]; c.commit(); c.close()
        context.user_data["awaiting_trx_order"]=oid
        await q.message.reply_text(f"💳 Nagad Payment\n\nFile: {r['title']}\nAmount: ৳{r['bdt']}\n\nSend payment to Nagad number:\n`{NAGAD_NUMBER or 'Admin has not set the Nagad number yet.'}`\n\nPayment করার পর Transaction ID (TrxID) পাঠান।",parse_mode="Markdown")
        return
    if data.startswith("buystars:"):
        fid=int(data.split(":")[1]); c=db(); r=c.execute("SELECT * FROM files WHERE id=? AND active=1",(fid,)).fetchone(); c.close()
        if not r: await q.message.reply_text("File unavailable."); return
        if r["stars"]<1: await q.message.reply_text("Stars price not set."); return
        payload=f"file:{fid}:user:{uid}"
        try:
            await context.bot.send_invoice(q.message.chat_id,title=r["title"][:32],description=(r["description"] or "Digital file")[:255],
                payload=payload,provider_token="",currency="XTR",prices=[LabeledPrice("Digital file",r["stars"])])
        except Exception as e: logging.exception(e); await q.message.reply_text("Invoice could not be created. Check bot setup and Stars settings.")
        return
    if data=="purchases":
        c=db(); rows=c.execute("SELECT o.id,o.status,f.title FROM orders o JOIN files f ON o.file_id=f.id WHERE o.user_id=? ORDER BY o.id DESC",(uid,)).fetchall(); c.close()
        if not rows: await q.message.reply_text("No purchase requests yet."); return
        await q.message.reply_text("\n".join(f"#{r['id']} • {r['title']} • {r['status']}" for r in rows)); return
    if data.startswith("approve:") or data.startswith("reject:"):
        if uid!=ADMIN_ID: await q.message.reply_text("Admin only."); return
        action,oid=data.split(":"); oid=int(oid); c=db()
        o=c.execute("SELECT o.*,f.file_id,f.title FROM orders o JOIN files f ON o.file_id=f.id WHERE o.id=?",(oid,)).fetchone()
        if not o or o["status"]!="pending": c.close(); await q.message.reply_text("Order not found or already handled."); return
        if action=="approve":
            c.execute("UPDATE orders SET status='paid' WHERE id=?",(oid,)); c.commit(); c.close()
            try: await context.bot.send_document(o["user_id"],o["file_id"],caption=f"✅ Payment approved!\n📁 {o['title']}")
            except Exception: await context.bot.send_message(o["user_id"],"Payment approved, but automatic file delivery failed. Contact admin.")
            await q.message.reply_text(f"Order #{oid} approved and file sent.")
        else:
            c.execute("UPDATE orders SET status='rejected' WHERE id=?",(oid,)); c.commit(); c.close()
            await context.bot.send_message(o["user_id"],f"❌ Your payment request for order #{oid} was rejected. Contact admin if you think this is a mistake.")
            await q.message.reply_text(f"Order #{oid} rejected.")
        return

async def text_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; msg=update.message
    promo=context.user_data.get("promo_submit")
    if promo and msg.text:
        step=promo if isinstance(promo,str) else "name"
        if step=="name": context.user_data["promo_submit"]="link"; context.user_data["promo_name"]=msg.text.strip(); await msg.reply_text("Send your channel link (https://t.me/...)."); return
        if step=="link":
            link=msg.text.strip()
            if not link.startswith("https://t.me/"): await msg.reply_text("Please send a valid https://t.me/ channel link."); return
            context.user_data["promo_submit"]="text"; context.user_data["promo_link"]=link; await msg.reply_text("Send promotional text (up to 500 characters).") ; return
        if step=="text":
            promo_text=msg.text.strip()[:500]; name=context.user_data.pop("promo_name",""); link=context.user_data.pop("promo_link",""); context.user_data.pop("promo_submit",None)
            c=db(); c.execute("INSERT INTO promo_requests(user_id,channel_name,channel_link,promo_text) VALUES(?,?,?,?)",(uid,name,link,promo_text)); pid=c.execute("SELECT last_insert_rowid()").fetchone()[0]; c.commit(); c.close()
            await msg.reply_text("📢 Promotion request submitted for Admin review.")
            if ADMIN_ID: await context.bot.send_message(ADMIN_ID,f"📢 CHANNEL PROMOTION REQUEST\nRequest: #{pid}\nUser: {msg.from_user.full_name} (@{msg.from_user.username or 'no username'}) / {uid}\nChannel: {name}\nLink: {link}\nText: {promo_text}")
            return
    admin_input=context.user_data.get("admin_input")
    if admin_input and (uid==ADMIN_ID or (admin_input=="gift" and has_perm(uid,"gift")) or (admin_input=="redeem_create" and has_perm(uid,"redeem"))):
        parts=msg.text.strip().split()
        try:
            if admin_input=="gift" and len(parts)==2:
                target,amount=int(parts[0]),int(parts[1]); c=db(); c.execute("INSERT OR IGNORE INTO users(user_id) VALUES(?)",(target,)); c.execute("UPDATE users SET credits=credits+? WHERE user_id=?",(amount,target)); c.commit(); c.close(); await context.bot.send_message(target,f"🎁 Admin gifted you {amount} credits!"); await msg.reply_text("Gift sent.")
            elif admin_input=="redeem_create" and len(parts)==3:
                code,reward,limit=parts[0],int(parts[1]),int(parts[2]); c=db(); c.execute("INSERT OR REPLACE INTO redeem(code,reward,max_uses,uses,active) VALUES(?,?,?,0,1)",(code.upper(),reward,limit)); c.commit(); c.close(); await msg.reply_text(f"Redeem created: {code.upper()} • {reward} credits • limit {limit}")
            else: await msg.reply_text("Format not recognized. Try again."); return
        except Exception as e: await msg.reply_text(f"Could not process: {e}"); return
        context.user_data.pop("admin_input",None); return
    if context.user_data.get("redeem_input") and msg.text:
        code=msg.text.strip().upper(); c=db(); r=c.execute("SELECT * FROM redeem WHERE code=? AND active=1",(code,)).fetchone()
        if not r: c.close(); context.user_data.pop("redeem_input",None); await msg.reply_text("Invalid or inactive code."); return
        if r["uses"]>=r["max_uses"] or c.execute("SELECT 1 FROM redeem_used WHERE code=? AND user_id=?",(code,uid)).fetchone(): c.close(); context.user_data.pop("redeem_input",None); await msg.reply_text("Code expired, limit reached, or already used."); return
        c.execute("INSERT INTO users(user_id) VALUES(?) ON CONFLICT(user_id) DO NOTHING",(uid,)); c.execute("UPDATE users SET credits=credits+? WHERE user_id=?",(r["reward"],uid)); c.execute("UPDATE redeem SET uses=uses+1 WHERE code=?",(code,)); c.execute("INSERT INTO redeem_used(code,user_id) VALUES(?,?)",(code,uid)); c.commit(); c.close(); context.user_data.pop("redeem_input",None); await msg.reply_text(f"🎉 Redeemed! +{r['reward']} credits.");
        if ADMIN_ID: await context.bot.send_message(ADMIN_ID,f"🎟 Redeem used: {code}\nUser: @{msg.from_user.username or 'no username'} / {uid}")
        return
    awaiting=context.user_data.get("awaiting_trx_order")
    if awaiting and msg.text:
        trx=msg.text.strip()
        if len(trx)<5 or len(trx)>100:
            await msg.reply_text("Valid TrxID পাঠান (5-100 characters)."); return
        c=db(); o=c.execute("SELECT o.*,f.title,f.bdt FROM orders o JOIN files f ON o.file_id=f.id WHERE o.id=? AND o.user_id=?",(awaiting,uid)).fetchone()
        if not o or o["status"]!="pending": c.close(); context.user_data.pop("awaiting_trx_order",None); await msg.reply_text("Order not found."); return
        c.execute("UPDATE orders SET payload=? WHERE id=?",(trx,awaiting)); c.commit(); c.close()
        context.user_data.pop("awaiting_trx_order",None)
        kb=InlineKeyboardMarkup([[InlineKeyboardButton("✅ Approve",callback_data=f"approve:{awaiting}"),InlineKeyboardButton("❌ Reject",callback_data=f"reject:{awaiting}")]])
        if ADMIN_ID:
            await context.bot.send_message(ADMIN_ID,f"💳 Nagad payment verification\nOrder: #{awaiting}\nUser: @{msg.from_user.username or 'no username'} / {uid}\nFile: {o['title']}\nAmount: ৳{o['bdt']}\nTrxID: {trx}",reply_markup=kb)
        await msg.reply_text("✅ TrxID received. Admin verification pending.")
        return
    action=context.user_data.get("manager_action")
    if action and uid==ADMIN_ID:
        try: target=int(msg.text.strip())
        except ValueError: await msg.reply_text("Send a numeric Telegram user ID."); return
        c=db()
        if action=="add": c.execute("INSERT OR IGNORE INTO managers(user_id) VALUES(?)",(target,))
        else: c.execute("DELETE FROM managers WHERE user_id=?",(target,))
        c.commit(); c.close(); context.user_data.pop("manager_action",None)
        await msg.reply_text(f"Manager {'added' if action=='add' else 'removed'}: {target}"); return
    c=db(); d=c.execute("SELECT * FROM drafts WHERE user_id=?",(uid,)).fetchone(); c.close()
    if not d: return
    if d["step"]=="title":
        c=db(); c.execute("UPDATE drafts SET title=?,step=? WHERE user_id=?",(msg.text,"description",uid)); c.commit(); c.close(); await msg.reply_text("Send a short description."); return
    if d["step"]=="description":
        c=db(); c.execute("UPDATE drafts SET description=?,step=? WHERE user_id=?",(msg.text,"file",uid)); c.commit(); c.close(); await msg.reply_text("Now send the actual file (document/video/audio/photo)."); return
    if d["step"]=="bdt":
        try: price=int(msg.text); assert price>0
        except: await msg.reply_text("Enter a positive whole-number Tk price."); return
        c=db(); c.execute("UPDATE drafts SET bdt=?,step=? WHERE user_id=?",(price,"stars",uid)); c.commit(); c.close(); await msg.reply_text("Send Stars price (whole number)."); return
    if d["step"]=="creditprice":
        try: price=int(msg.text); assert price>=0
        except: await msg.reply_text("Enter zero or a positive credit price."); return
        c=db(); c.execute("UPDATE drafts SET credits=?,step=? WHERE user_id=?",(price,"publish",uid)); c.commit(); c.close(); await msg.reply_text("Ready to publish. Send /publish."); return
    if d["step"]=="stars":
        try: price=int(msg.text); assert price>0
        except: await msg.reply_text("Enter a positive Stars price."); return
        c=db(); c.execute("UPDATE drafts SET stars=?,step=? WHERE user_id=?",(price,"publish",uid)); c.commit(); c.close()
        c=db(); c.execute("UPDATE drafts SET step=? WHERE user_id=?",("creditprice",uid)); c.commit(); c.close(); await msg.reply_text("Send credit price (integer). Then /publish."); return

async def media_handler(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id; msg=update.message
    if not is_manager(uid) or not has_perm(uid,"upload"): return
    c=db(); d=c.execute("SELECT * FROM drafts WHERE user_id=?",(uid,)).fetchone(); c.close()
    if not d: return
    if d["step"]=="photo" and msg.photo:
        c=db(); c.execute("UPDATE drafts SET photo=?,step=? WHERE user_id=?",(msg.photo[-1].file_id,"title",uid)); c.commit(); c.close()
        await msg.reply_text("Send file title."); return
    if d["step"]=="file":
        item=msg.document or msg.video or msg.audio
        if not item: await msg.reply_text("Please send a document, video or audio file."); return
        name=getattr(item,"file_name",None) or "uploaded_file"
        c=db(); c.execute("UPDATE drafts SET file_id=?,file_name=?,step=? WHERE user_id=?",(item.file_id,name,"bdt",uid)); c.commit(); c.close()
        await msg.reply_text("Send Tk price (whole number)."); return

async def publish(update: Update, context: ContextTypes.DEFAULT_TYPE):
    uid=update.effective_user.id
    if not is_manager(uid) or not has_perm(uid,"upload"): return
    c=db(); d=c.execute("SELECT * FROM drafts WHERE user_id=? AND step='publish'",(uid,)).fetchone()
    if not d: c.close(); await update.message.reply_text("Upload workflow incomplete. Use /panel then Upload."); return
    c.execute("INSERT INTO files(manager_id,uploader_name,uploader_username,photo,title,description,file_id,file_name,bdt,stars,credit_price) VALUES(?,?,?,?,?,?,?,?,?,?,?)",
        (uid,update.effective_user.full_name,update.effective_user.username,d["photo"],d["title"],d["description"],d["file_id"],d["file_name"],d["bdt"],d["stars"],d["credits"]))
    c.execute("DELETE FROM drafts WHERE user_id=?",(uid,)); c.commit(); c.close()
    await update.message.reply_text("✅ File published to the store.")

async def precheckout(update: Update, context: ContextTypes.DEFAULT_TYPE):
    q=update.pre_checkout_query
    try:
        parts=q.invoice_payload.split(":")
        fid=int(parts[1]); intended_uid=int(parts[3])
        c=db(); r=c.execute("SELECT id FROM files WHERE id=? AND active=1",(fid,)).fetchone(); c.close()
        valid=(parts[0]=="file" and intended_uid==q.from_user.id and r is not None and q.currency=="XTR")
    except Exception:
        valid=False
    await q.answer(ok=valid, error_message=None if valid else "This invoice is invalid or unavailable.")

async def paid(update: Update, context: ContextTypes.DEFAULT_TYPE):
    msg=update.message; payload=msg.successful_payment.invoice_payload
    try: fid=int(payload.split(":")[1]); uid=msg.from_user.id
    except: await msg.reply_text("Payment received, but file lookup failed. Contact admin."); return
    c=db(); r=c.execute("SELECT * FROM files WHERE id=? AND active=1",(fid,)).fetchone()
    if r:
        c.execute("INSERT INTO orders(user_id,file_id,method,status,payload) VALUES(?,?,?,?,?)",(uid,fid,"Stars","paid",payload)); c.commit()
    c.close()
    if not r: await msg.reply_text("Payment received. Admin needs to resolve the delivery."); return
    try: await context.bot.send_document(uid,r["file_id"],caption=f"✅ Purchase complete: {r['title']}")
    except Exception: await msg.reply_text("Payment was successful, but automatic delivery failed. Contact admin.")
    if ADMIN_ID: await context.bot.send_message(ADMIN_ID,f"⭐ NEW FILE PURCHASE — PAID\n👤 Buyer: {msg.from_user.full_name}\n🔗 Username: @{msg.from_user.username or 'not set'}\n🆔 User ID: {uid}\n📁 File Name: {r['title']}\n🗂️ File ID: #{fid}\n💳 Payment: Telegram Stars\n⭐ Amount: {msg.successful_payment.total_amount} Stars\n🟢 Status: PAID")

def main():
    if not TOKEN or not ADMIN_ID: raise SystemExit("Set BOT_TOKEN and ADMIN_ID environment variables.")
    app=Application.builder().token(TOKEN).build()
    app.add_handler(CommandHandler("start",start)); app.add_handler(CommandHandler("panel",panel)); app.add_handler(CommandHandler("publish",publish))
    app.add_handler(CallbackQueryHandler(callbacks)); app.add_handler(PreCheckoutQueryHandler(precheckout))
    app.add_handler(MessageHandler(filters.SUCCESSFUL_PAYMENT,paid))
    app.add_handler(MessageHandler(filters.PHOTO | filters.Document.ALL | filters.VIDEO | filters.AUDIO,media_handler))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND & filters.Regex(r"^(🛍️ Browse Files|📦 My Purchases|💳 My Credits|🎁 Redeem Code|👥 Referral|📢 Channel Promotion|⚙️ Manager/Admin Panel)$"),menu_text))
    app.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND,text_handler))
    app.run_polling()

if __name__=="__main__": main()
