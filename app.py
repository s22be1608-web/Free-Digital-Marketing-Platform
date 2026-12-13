"""
Free AI-Powered Digital Marketing Platform  (with Global Product Showcase)
--------------------------------------------------------------------------
Single-file Streamlit app.  Tools: Streamlit (UI), Groq (AI), SQLite (database).
Model: openai/gpt-oss-120b

Secrets needed (set in Streamlit Cloud -> App settings -> Secrets):
    GROQ_API_KEY = "your-key"
    ADMIN_EMAIL  = "you@example.com"   # optional: this email becomes Admin
"""

import calendar
import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

import streamlit as st

# ------------------------------------------------------------------
# 1. SETTINGS
# ------------------------------------------------------------------
MODEL = "openai/gpt-oss-120b"
DB_PATH = "marketing_platform.db"
AI_LIMIT_PER_HOUR = 20      # rate limit: AI requests per user per hour
MAX_FAILED_LOGINS = 5       # lock account after this many wrong attempts
LOCK_MINUTES = 10
MAX_IMAGE_MB = 2            # product image size limit
MAX_PRODUCTS_PER_USER = 30  # keeps the free database small

PLATFORMS = ["Facebook", "Instagram", "WhatsApp Business", "TikTok", "YouTube",
             "LinkedIn", "X (Twitter)", "Pinterest", "Email"]
LANGUAGES = ["English", "Urdu", "Both English and Urdu"]
TONES = ["Friendly", "Professional", "Funny", "Inspiring", "Urgent (limited offer)", "Simple and honest"]
BUSINESS_CATEGORIES = ["Clothing & Fashion", "Food & Bakery", "Beauty & Cosmetics", "Handmade & Crafts",
                       "Electronics & Mobile", "Home & Furniture", "Education & Tutoring",
                       "Freelance Services", "Health & Fitness", "Grocery & Retail", "Other"]
CONTENT_CATEGORIES = ["Content Generator", "Captions", "Hashtags", "Product Marketing",
                      "Marketing Strategy", "Growth Tips", "Design Ideas", "Other"]
TOOL_NAMES = {"content": "AI Content Generator", "caption": "Caption Generator",
              "hashtag": "Hashtag Generator", "product": "Product Marketing",
              "strategy": "Marketing Strategy", "growth": "Growth Assistant",
              "design": "Design Ideas"}
SECURITY_QUESTIONS = ["What was the name of your first school?", "What is your favourite food?",
                      "What is the name of your first pet?", "In which city were you born?"]

# Words that we refuse to help with (responsible AI use)
BLOCKED_WORDS = ["fake review", "fake reviews", "fake testimonial", "fake followers", "buy followers",
                 "fake engagement", "bot likes", "fake likes", "guaranteed cure", "fake giveaway",
                 "scam", "fake discount"]

SYSTEM_PROMPT = (
    "You are a friendly digital marketing assistant for small businesses, home-based sellers, "
    "students and freelancers (mainly in Pakistan). Rules: use simple words. Focus only on FREE and "
    "ORGANIC marketing. Never suggest fake reviews, fake followers, fake engagement, spam, "
    "misleading claims, false guarantees, or using copyrighted images/music without permission. "
    "Never say paid ads are free. Do not invent statistics or trending data. If you are unsure, say so. "
    "Format the answer clearly with short headings and bullet points."
)


# ------------------------------------------------------------------
# 2. DATABASE (SQLite)  - every query uses ? placeholders = no SQL injection
# ------------------------------------------------------------------
def q(sql, args=(), one=False):
    """Run one SQL query safely and return rows."""
    con = sqlite3.connect(DB_PATH)
    con.row_factory = sqlite3.Row
    try:
        cur = con.execute(sql, args)
        rows = cur.fetchall()
        con.commit()
    finally:
        con.close()
    if one:
        return rows[0] if rows else None
    return rows


def now():
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")


LESSONS = [
    ("1. Digital Marketing Basics",
     "Digital marketing means promoting your product online. Organic marketing is FREE: you post useful content, "
     "answer customers, and build trust over time. Paid ads cost money, so this platform focuses on organic work.\n\n"
     "Start with 3 steps: (1) know your customer, (2) pick ONE or TWO platforms, (3) post regularly."),
    ("2. Social Media Marketing",
     "Choose the platform where your customers already spend time. Post 3-5 times a week, reply to every comment "
     "and message, and use clear photos. Be consistent - small daily effort beats a big one-time effort."),
    ("3. Content Marketing",
     "Content = anything useful you share: photos, short videos, tips, customer stories (with permission). "
     "Use the 3-1-1 idea: 3 helpful posts, 1 behind-the-scenes post, 1 selling post."),
    ("4. SEO Basics",
     "SEO helps people find you on Google. Use words customers search for in your page name, product titles and "
     "descriptions. Create a free Google Business Profile. Keep titles clear and photos named properly."),
    ("5. Facebook Marketing",
     "Create a Facebook Page (not just a profile). Add phone, address and WhatsApp link. Post photos with prices, "
     "join local buying/selling groups ONLY where allowed, and never spam groups."),
    ("6. Instagram Marketing",
     "Use a business account. Write a clear bio with a link to WhatsApp. Mix Reels, Stories and photo posts. "
     "Use 5-10 relevant hashtags, not 30 random ones."),
    ("7. WhatsApp Business",
     "Install the free WhatsApp Business app. Set up a catalog, a greeting message, quick replies and labels. "
     "Only message people who agreed to hear from you - never send bulk unwanted messages."),
    ("8. Email Marketing",
     "Collect emails only with permission (for example a sign-up sheet or form). Send useful emails, offer an "
     "unsubscribe option, and keep emails short. Many email tools have free plans with limits."),
    ("9. Organic Marketing Strategies",
     "Ask happy customers for honest reviews (never fake ones), share customer photos with permission, "
     "collaborate with nearby small businesses, post consistently, and answer questions fast."),
]

RESOURCES = [
    ("Graphic Design", "Canva (free plan)", "https://www.canva.com", "Posts, banners, logos. Some items are Pro-only."),
    ("Graphic Design", "Adobe Express (free plan)", "https://www.adobe.com/express", "Quick social posts and videos."),
    ("Graphic Design", "Photopea", "https://www.photopea.com", "Free online photo editor (shows ads)."),
    ("Graphic Design", "GIMP", "https://www.gimp.org", "Free open-source image editor to install."),
    ("Stock Images", "Unsplash", "https://unsplash.com", "Free photos. Read the license before use."),
    ("Stock Images", "Pexels", "https://www.pexels.com", "Free photos and videos."),
    ("Stock Images", "Pixabay", "https://pixabay.com", "Free images. Check each license."),
    ("SEO", "Google Search Console", "https://search.google.com/search-console", "Free: see how Google finds your website."),
    ("SEO", "Google Business Profile", "https://www.google.com/business", "Free: show your shop on Google Maps."),
    ("SEO", "Google Trends", "https://trends.google.com", "Free: see what people search for."),
    ("Social Media Management", "Meta Business Suite", "https://business.facebook.com", "Free: schedule Facebook and Instagram posts."),
    ("Social Media Management", "Buffer (free plan)", "https://buffer.com", "Limited free scheduling."),
    ("Learning", "Google Digital Garage", "https://learndigital.withgoogle.com/digitalgarage", "Free digital marketing courses."),
    ("Learning", "HubSpot Academy", "https://academy.hubspot.com", "Free marketing lessons."),
    ("Learning", "Meta Blueprint", "https://www.facebook.com/business/learn", "Free Facebook and Instagram lessons."),
    ("Templates", "Canva Templates", "https://www.canva.com/templates", "Free templates (some Pro-only)."),
    ("Templates", "Mailchimp (free plan)", "https://mailchimp.com", "Email marketing with a small free plan."),
]

LIMITATIONS = """
- **Free AI limits:** The free Groq API has usage limits. If you see a limit message, wait a few minutes and try again.
- **Free hosting limits:** Streamlit Community Cloud may put the app to sleep, restart it, or reset the database file.
  Save important content (and your product photos) by keeping a copy on your phone or computer.
- **Internet needed:** All AI tools need an internet connection.
- **No auto-posting:** This app does NOT post to social media for you. Automatic posting needs official API approval
  from each platform, and some platforms do not allow free publishing.
- **No live analytics:** Real analytics need a connection to your social media accounts, which this app does not have.
  The dashboard only shows your activity inside this app.
- **Product Showcase:** Products listed in the showcase are public and can be seen by anyone who has the app link.
  The app does not take payments and does not deliver goods. Buyers and sellers deal with each other directly.
- **Image and design licenses:** Free image and design sites have license rules. Always read them.
- **AI can be wrong:** Check facts, prices, phone numbers and claims before you post anything.
- **No free paid ads:** This platform does not run advertisements. It helps with free, organic marketing only.
- **Email verification and email password reset are not available** (no email service is used). Password reset
  uses a security question instead.
"""

PRIVACY = """
**What we store:** your name, email, a hashed (scrambled) password, your saved content, plans, products and activity.

**What we do not do:** we never store your password in readable form, never sell your data, and never collect your
customers' information.

**Public information:** when you add a product to the Product Showcase, its name, photo, price, description, your
business name and the WhatsApp number / link you type there become **public**. Your email is never shown.
Do not enter a phone number you do not want to share.

**Your control:** you can edit your profile, hide or delete products, delete saved content, or delete your whole
account at any time (Profile Settings -> Delete Account). Deleting your account removes your data from this app.

**AI:** text you type into AI tools is sent to Groq to create the answer. Do not type passwords, bank details or
private customer data.
"""

TERMS = """
By using this platform you agree to:
- Follow all laws and the rules of the social media platforms you use.
- **No fake engagement**, fake reviews, fake followers or fake testimonials.
- **No misleading or fraudulent advertisements**, false health or income claims.
- **No spam** and no unwanted bulk messages.
- **No copyrighted images, music or text** without permission or a proper license.
- **Only list products you really sell**, with honest photos, prices and descriptions. No illegal, stolen,
  counterfeit, adult or dangerous items.
- **No unauthorized collection** of other people's personal information.
- Check AI output before publishing. You are responsible for what you post.

The admin may hide products or disable accounts that break these rules. This service is provided free "as is",
without guarantees.
"""

FAQS = [
    ("Is this app really free?", "Yes. The app never charges you. The free services behind it (Groq, GitHub, Streamlit "
     "Cloud) have limits - see the Limitations tab."),
    ("Who can see my products?", "Anyone with the app link can see the products you publish in the Product Showcase - "
     "no login needed. You can hide a product at any time in 'My Products'."),
    ("How do I share one product?", "Open the Product Showcase, find your product's ID number, and add "
     "?product=ID to the end of your app link. Example: https://your-app.streamlit.app/?product=5"),
    ("Can this app post for me?", "No. Copy your content and post it yourself on your social media account."),
    ("Can I run paid ads here?", "No. This app is for free, organic marketing only."),
    ("The AI gives an error. What do I do?", "Wait a minute and try again. You may have reached the free usage limit."),
    ("How do I change the language?", "Choose English, Urdu or both inside each AI tool."),
]


@st.cache_resource
def init_db():
    """Create tables (once) and add starter lessons and resources."""
    q("""CREATE TABLE IF NOT EXISTS users(
        id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT, email TEXT UNIQUE, business TEXT DEFAULT '',
        pw_hash TEXT, salt TEXT, question TEXT, answer_hash TEXT, role TEXT DEFAULT 'user',
        active INTEGER DEFAULT 1, failed INTEGER DEFAULT 0, locked_until TEXT DEFAULT '', created TEXT)""")
    q("""CREATE TABLE IF NOT EXISTS content(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, category TEXT, title TEXT, body TEXT, created TEXT)""")
    q("""CREATE TABLE IF NOT EXISTS plans(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, plan_date TEXT, platform TEXT,
        idea TEXT, status TEXT, created TEXT)""")
    q("""CREATE TABLE IF NOT EXISTS activity(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, action TEXT, created TEXT)""")
    q("""CREATE TABLE IF NOT EXISTS reports(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, message TEXT, status TEXT DEFAULT 'open', created TEXT)""")
    q("CREATE TABLE IF NOT EXISTS settings(key TEXT PRIMARY KEY, value TEXT)")
    q("""CREATE TABLE IF NOT EXISTS resources(
        id INTEGER PRIMARY KEY AUTOINCREMENT, category TEXT, title TEXT, url TEXT, note TEXT)""")
    q("CREATE TABLE IF NOT EXISTS lessons(id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT, body TEXT)")
    q("""CREATE TABLE IF NOT EXISTS products(
        id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER, name TEXT, category TEXT, price TEXT DEFAULT '',
        description TEXT, whatsapp TEXT DEFAULT '', link TEXT DEFAULT '', image BLOB,
        active INTEGER DEFAULT 1, created TEXT)""")
    if q("SELECT COUNT(*) c FROM lessons", one=True)["c"] == 0:
        for t, b in LESSONS:
            q("INSERT INTO lessons(title, body) VALUES(?,?)", (t, b))
    if q("SELECT COUNT(*) c FROM resources", one=True)["c"] == 0:
        for c, t, u, n in RESOURCES:
            q("INSERT INTO resources(category, title, url, note) VALUES(?,?,?,?)", (c, t, u, n))
    return True


def get_setting(key, default=""):
    row = q("SELECT value FROM settings WHERE key=?", (key,), one=True)
    return row["value"] if row else default


def set_setting(key, value):
    q("INSERT INTO settings(key, value) VALUES(?,?) ON CONFLICT(key) DO UPDATE SET value=excluded.value",
      (key, value))


def log(uid, action):
    q("INSERT INTO activity(user_id, action, created) VALUES(?,?,?)", (uid, action, now()))


def secret(name):
    """Read a secret from Streamlit secrets or environment. Never hard-code keys."""
    try:
        return str(st.secrets[name])
    except Exception:
        return os.environ.get(name, "")


# ------------------------------------------------------------------
# 3. SECURITY: passwords, validation, login
# ------------------------------------------------------------------
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


def hash_text(text, salt_hex):
    return hashlib.pbkdf2_hmac("sha256", text.encode(), bytes.fromhex(salt_hex), 200_000).hex()


def strong_password(pw):
    return len(pw) >= 8 and re.search(r"[A-Za-z]", pw) and re.search(r"\d", pw)


def register_user(name, email, pw, question, answer):
    name, email = name.strip(), email.strip().lower()
    if len(name) < 2:
        return "Please enter your name."
    if not EMAIL_RE.match(email):
        return "Please enter a valid email address."
    if not strong_password(pw):
        return "Password must be at least 8 characters and include letters and numbers."
    if len(answer.strip()) < 2:
        return "Please answer the security question."
    if q("SELECT id FROM users WHERE email=?", (email,), one=True):
        return "This email is already registered."
    salt = secrets.token_hex(16)
    is_first = q("SELECT COUNT(*) c FROM users", one=True)["c"] == 0
    admin_email = secret("ADMIN_EMAIL").strip().lower()
    role = "admin" if (is_first and not admin_email) or (admin_email and email == admin_email) else "user"
    q("""INSERT INTO users(name, email, pw_hash, salt, question, answer_hash, role, created)
         VALUES(?,?,?,?,?,?,?,?)""",
      (name, email, hash_text(pw, salt), salt, question, hash_text(answer.strip().lower(), salt), role, now()))
    return None


def check_login(email, pw):
    """Returns (user_row, error_message)."""
    user = q("SELECT * FROM users WHERE email=?", (email.strip().lower(),), one=True)
    if not user:
        return None, "Wrong email or password."
    if not user["active"]:
        return None, "This account is disabled. Please contact support."
    if user["locked_until"] and user["locked_until"] > now():
        return None, f"Too many wrong attempts. Try again after {LOCK_MINUTES} minutes."
    if hmac.compare_digest(hash_text(pw, user["salt"]), user["pw_hash"]):
        q("UPDATE users SET failed=0, locked_until='' WHERE id=?", (user["id"],))
        return user, None
    register_failure(user)
    return None, "Wrong email or password."


def register_failure(user):
    failed = user["failed"] + 1
    locked = ""
    if failed >= MAX_FAILED_LOGINS:
        locked = (datetime.now(timezone.utc) + timedelta(minutes=LOCK_MINUTES)).strftime("%Y-%m-%d %H:%M:%S")
        failed = 0
    q("UPDATE users SET failed=?, locked_until=? WHERE id=?", (failed, locked, user["id"]))


def current_user():
    uid = st.session_state.get("uid")
    if not uid:
        return None
    user = q("SELECT * FROM users WHERE id=?", (uid,), one=True)
    if not user or not user["active"]:      # deleted or disabled while logged in
        st.session_state.clear()
        return None
    return user


def delete_user(uid):
    for table in ("content", "plans", "activity", "reports", "products"):
        q(f"DELETE FROM {table} WHERE user_id=?", (uid,))    # table names are fixed, not user input
    q("DELETE FROM users WHERE id=?", (uid,))


# ------------------------------------------------------------------
# 4. AI HELPER (Groq)
# ------------------------------------------------------------------
def ai_call(user, prompt, lang, tool):
    """Send a prompt to Groq. Returns text or None. Includes safety checks and rate limit."""
    if tool in get_setting("disabled_tools").split(","):
        st.warning("This tool is turned off by the admin right now.")
        return None
    api_key = secret("GROQ_API_KEY")
    if not api_key:
        st.error("The AI key is not set. The app owner must add GROQ_API_KEY in Streamlit Secrets.")
        return None
    if any(w in prompt.lower() for w in BLOCKED_WORDS):
        st.error("Sorry, I can't help with fake reviews, fake engagement, scams or misleading content. "
                 "Please ask for honest, organic marketing help.")
        return None
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
    used = q("SELECT COUNT(*) c FROM activity WHERE user_id=? AND action LIKE 'ai:%' AND created>?",
             (user["id"], since), one=True)["c"]
    if used >= AI_LIMIT_PER_HOUR:
        st.warning(f"You reached the limit of {AI_LIMIT_PER_HOUR} AI requests per hour. Please try again later.")
        return None

    if lang == "Urdu":
        prompt += "\n\nWrite the answer in simple Urdu (Urdu script). Keep brand names and hashtags in English."
    elif lang == "Both English and Urdu":
        prompt += "\n\nGive the answer in English first, then the same in simple Urdu (Urdu script)."

    try:
        from groq import Groq
        client = Groq(api_key=api_key)
        resp = client.chat.completions.create(
            model=MODEL,
            messages=[{"role": "system", "content": SYSTEM_PROMPT}, {"role": "user", "content": prompt}],
            temperature=0.7,
            max_completion_tokens=3000,
            reasoning_effort="low",
        )
        text = (resp.choices[0].message.content or "").strip()
        if not text:
            st.error("The AI returned an empty answer. Please try again.")
            return None
        log(user["id"], f"ai:{tool}")
        return text
    except Exception as e:
        msg = str(e)
        if "429" in msg or "rate" in msg.lower():
            st.error("The free AI limit was reached. Please wait a few minutes and try again.")
        elif "401" in msg or "invalid" in msg.lower():
            st.error("The AI key seems invalid. The app owner should check GROQ_API_KEY.")
        else:
            st.error("Something went wrong while contacting the AI. Please try again.")
        return None


def run_tool(user, key, prompt, lang, tool):
    with st.spinner("AI is writing... please wait"):
        out = ai_call(user, prompt, lang, tool)
    if out:
        st.session_state[key] = out


def show_result(user, key, category, title):
    """Show AI output with Copy, Save and Download."""
    text = st.session_state.get(key)
    if not text:
        return
    st.success("Done! Check the facts before you post.")
    st.markdown(text)
    with st.expander("📋 Copy text (use the copy icon at the top right of the box)"):
        st.code(text, language=None, wrap_lines=True)
    c1, c2 = st.columns(2)
    if c1.button("💾 Save to my content", key=key + "_save"):
        q("INSERT INTO content(user_id, category, title, body, created) VALUES(?,?,?,?,?)",
          (user["id"], category, title[:100], text, now()))
        log(user["id"], "save")
        st.toast("Saved! Find it in Saved Content.", icon="✅")
    c2.download_button("⬇️ Download as text file", text, file_name=f"{key}.txt", key=key + "_dl")


def go(page):
    st.session_state["nav_user"] = page


# ------------------------------------------------------------------
# 5. PAGES - TOOLS
# ------------------------------------------------------------------
def page_content(user):
    st.header("✍️ AI Content Generator")
    st.info("Fill in the form and click Generate. You can write in English or Urdu.")
    with st.form("f_content"):
        kind = st.selectbox("What do you want to create?", [
            "Social media captions", "Product description", "Marketing headlines", "Hashtags",
            "Promotional message", "Business introduction", "Call-to-action messages"])
        business = st.text_input("Business name", max_chars=80)
        about = st.text_area("What do you sell or offer? Add key details", max_chars=800)
        audience = st.text_input("Target audience (optional)", max_chars=120)
        c1, c2 = st.columns(2)
        tone = c1.selectbox("Tone", TONES)
        lang = c2.selectbox("Language", LANGUAGES)
        go_btn = st.form_submit_button("✨ Generate")
    if go_btn:
        if not about.strip():
            st.error("Please describe what you sell or offer.")
        else:
            prompt = (f"Create: {kind}.\nBusiness: {business}\nDetails: {about}\nAudience: {audience}\n"
                      f"Tone: {tone}. Give 3 different options where it makes sense. Be honest, no false claims.")
            run_tool(user, "out_content", prompt, lang, "content")
    show_result(user, "out_content", "Content Generator", f"{business or 'Content'}")


def page_caption(user):
    st.header("💬 Caption Generator")
    st.info("Get ready-to-use captions for your social media posts.")
    with st.form("f_caption"):
        topic = st.text_area("What is the post about?", max_chars=500,
                             placeholder="Example: New summer lawn suits, 15% off this weekend")
        c1, c2, c3 = st.columns(3)
        platform = c1.selectbox("Platform", PLATFORMS)
        tone = c2.selectbox("Tone", TONES)
        lang = c3.selectbox("Language", LANGUAGES)
        count = st.slider("How many captions?", 1, 10, 5)
        emojis = st.checkbox("Use emojis", value=True)
        go_btn = st.form_submit_button("✨ Generate captions")
    if go_btn:
        if not topic.strip():
            st.error("Please tell me what the post is about.")
        else:
            prompt = (f"Write {count} different captions for {platform}. Topic: {topic}. Tone: {tone}. "
                      f"{'Use a few emojis.' if emojis else 'Do not use emojis.'} Include a call to action. "
                      f"Respect {platform} style and length.")
            run_tool(user, "out_caption", prompt, lang, "caption")
    show_result(user, "out_caption", "Captions", f"Captions - {topic[:40] if topic else 'post'}")


def page_hashtag(user):
    st.header("#️⃣ Hashtag Generator")
    st.info("Hashtags help people find your posts. Use 5-15 relevant hashtags, not hundreds.")
    with st.form("f_hash"):
        category = st.selectbox("Business category", BUSINESS_CATEGORIES)
        topic = st.text_input("Topic or product", max_chars=120, placeholder="Example: handmade candles")
        c1, c2 = st.columns(2)
        platform = c1.selectbox("Platform", PLATFORMS)
        count = c2.slider("How many hashtags?", 5, 30, 15)
        go_btn = st.form_submit_button("✨ Generate hashtags")
    if go_btn:
        if not topic.strip():
            st.error("Please enter a topic or product.")
        else:
            prompt = (f"Generate {count} relevant hashtags for {platform}. Category: {category}. Topic: {topic}. "
                      "Group them: popular, niche, and local (Pakistan). Do NOT claim any hashtag is trending. "
                      "Add one short tip on how to use them.")
            run_tool(user, "out_hash", prompt, "English", "hashtag")
    show_result(user, "out_hash", "Hashtags", f"Hashtags - {topic[:40] if topic else 'topic'}")
    st.caption("⚠️ This app cannot see live trends. For real trending topics, check this free site:")
    st.link_button("Google Trends", "https://trends.google.com")


def page_product(user):
    st.header("🛍️ Product Marketing Assistant")
    st.info("Describe your product and get descriptions, benefits, promotion ideas and captions.")
    with st.form("f_product"):
        name = st.text_input("Product name", max_chars=80)
        details = st.text_area("Product details (material, size, price, features)", max_chars=800)
        audience = st.text_input("Who might buy it? (optional)", max_chars=120)
        parts = st.multiselect("What do you need?", [
            "Product description", "Product benefits", "Target customer suggestions",
            "Promotion ideas", "Marketing campaign ideas", "Promotional captions"],
            default=["Product description", "Product benefits", "Promotional captions"])
        lang = st.selectbox("Language", LANGUAGES)
        go_btn = st.form_submit_button("✨ Generate")
    if go_btn:
        if not name.strip() or not details.strip() or not parts:
            st.error("Please enter the product name, details, and choose at least one option.")
        else:
            prompt = (f"Product: {name}\nDetails: {details}\nAudience: {audience}\n"
                      f"Create these sections: {', '.join(parts)}. Use only the facts given. "
                      "Do not invent features, certificates or guarantees. Suggest only free, organic promotion.")
            run_tool(user, "out_product", prompt, lang, "product")
    show_result(user, "out_product", "Product Marketing", f"Product - {name or 'item'}")


def page_strategy(user):
    st.header("🎯 Marketing Strategy")
    tab1, tab2 = st.tabs(["Free Strategy Generator", "Business Growth Assistant"])
    with tab1:
        st.info("Answer a few questions and get a simple 30-day plan using free, organic methods.")
        with st.form("f_strategy"):
            name = st.text_input("Business name", max_chars=80)
            product = st.text_input("Product or service", max_chars=120)
            audience = st.text_input("Target audience", max_chars=120)
            category = st.selectbox("Business category", BUSINESS_CATEGORIES)
            goals = st.multiselect("Marketing goals", [
                "Get more followers", "Get more customers", "Increase sales", "Build brand name",
                "Get more WhatsApp messages", "Get local customers"])
            budget = st.selectbox("Available marketing budget", [
                "0 (no budget)", "Under 1,000 PKR", "1,000 - 5,000 PKR", "More than 5,000 PKR"])
            lang = st.selectbox("Language", LANGUAGES)
            go_btn = st.form_submit_button("✨ Create my strategy")
        if go_btn:
            if not name.strip() or not product.strip() or not audience.strip():
                st.error("Please fill in business name, product/service and target audience.")
            else:
                prompt = (f"Create a simple 30-day marketing strategy.\nBusiness: {name}\nProduct/Service: {product}\n"
                          f"Audience: {audience}\nCategory: {category}\nGoals: {', '.join(goals) or 'general growth'}\n"
                          f"Budget: {budget}\nUse ONLY free and organic methods. Include: best platforms, weekly "
                          "action steps, content ideas, free tools, how to measure results by hand, and common mistakes. "
                          "Do not suggest paid ads or fake engagement.")
                run_tool(user, "out_strategy", prompt, lang, "strategy")
        show_result(user, "out_strategy", "Marketing Strategy", f"Strategy - {name or 'business'}")
    with tab2:
        st.info("Get ideas to grow your reach and connect with customers - no ad money needed.")
        with st.form("f_growth"):
            platforms = st.multiselect("Where are you active now?", PLATFORMS, default=["Facebook"])
            problem = st.text_area("What is your biggest problem?", max_chars=500,
                                   placeholder="Example: I post daily but nobody comments")
            focus = st.multiselect("Help me with", [
                "Increase organic reach", "Customer engagement ideas", "Free marketing strategies",
                "Improve my social media profile"], default=["Increase organic reach"])
            lang2 = st.selectbox("Language ", LANGUAGES)
            go2 = st.form_submit_button("✨ Get growth ideas")
        if go2:
            if not problem.strip():
                st.error("Please tell me your problem.")
            else:
                prompt = (f"Business owner active on: {', '.join(platforms)}.\nProblem: {problem}\n"
                          f"Give practical advice on: {', '.join(focus)}. Only free and organic methods. "
                          "Give 8-10 clear action steps, starting with the easiest.")
                run_tool(user, "out_growth", prompt, lang2, "growth")
        show_result(user, "out_growth", "Growth Tips", "Growth ideas")


def page_design(user):
    st.header("🎨 Design Ideas")
    st.info("Get ideas for post designs, banners, colors and layouts. Then make them free in Canva or Photopea.")
    with st.form("f_design"):
        business = st.text_input("Business name", max_chars=80)
        category = st.selectbox("Business category", BUSINESS_CATEGORIES)
        occasion = st.text_input("Occasion or offer (optional)", max_chars=120, placeholder="Example: Eid sale")
        mood = st.selectbox("Mood", ["Modern and clean", "Warm and traditional", "Bold and colorful",
                                     "Luxury and elegant", "Fun and youthful"])
        lang = st.selectbox("Language", LANGUAGES)
        go_btn = st.form_submit_button("✨ Get design ideas")
    if go_btn:
        if not business.strip():
            st.error("Please enter your business name.")
        else:
            prompt = (f"Business: {business}, category: {category}, occasion: {occasion}, mood: {mood}.\n"
                      "Give: 5 social media post design ideas, 3 promotional banner ideas, 3 color combinations "
                      "(with HEX codes), 3 simple layout suggestions, and tips for readable text. "
                      "Remind the user to use only images they own or that have a free license.")
            run_tool(user, "out_design", prompt, lang, "design")
    show_result(user, "out_design", "Design Ideas", f"Design - {business or 'ideas'}")
    st.subheader("Free design tools")
    c1, c2, c3 = st.columns(3)
    c1.link_button("Canva", "https://www.canva.com")
    c2.link_button("Photopea", "https://www.photopea.com")
    c3.link_button("Free photos (Pexels)", "https://www.pexels.com")
    st.caption("Always read the license of images and templates before using them for business.")


# ------------------------------------------------------------------
# 5B. PRODUCT SHOWCASE  (public: everyone in the world can see it)
# ------------------------------------------------------------------
def show_img(data):
    """Show an image that fits its box (works on old and new Streamlit)."""
    try:
        st.image(data, width="stretch")
    except Exception:
        try:
            st.image(data)
        except Exception:
            st.caption("(Image could not be shown)")


def clean_whatsapp(number):
    """Keep digits only. Returns '' if not a valid international number."""
    digits = re.sub(r"\D", "", number or "")
    return digits if 10 <= len(digits) <= 15 else ""


def check_product_input(name, desc, whatsapp, link):
    """Returns (error_message, clean_whatsapp)."""
    if len(name.strip()) < 2:
        return "Please enter the product name.", ""
    if len(desc.strip()) < 10:
        return "Please write a short description (at least 10 characters).", ""
    text = (name + " " + desc).lower()
    if any(w in text for w in BLOCKED_WORDS):
        return "Misleading words (fake reviews, scam, fake discount etc.) are not allowed in products.", ""
    wa = clean_whatsapp(whatsapp)
    if whatsapp.strip() and not wa:
        return "WhatsApp number must include the country code, for example 923001234567.", ""
    if link.strip() and not link.strip().startswith(("https://", "http://")):
        return "The link must start with https://", ""
    if not wa and not link.strip():
        return "Please add a WhatsApp number or a link so buyers can contact you.", ""
    return None, wa


def read_image(uploaded):
    """Returns (bytes_or_None, error_message_or_None)."""
    if uploaded is None:
        return None, None
    data = uploaded.getvalue()
    if len(data) > MAX_IMAGE_MB * 1024 * 1024:
        return None, f"Image is too big. Please use a photo under {MAX_IMAGE_MB} MB."
    return data, None


def product_card(p):
    seller = p["business"] or p["seller"]
    with st.container(border=True, key=f"prod_{p['id']}"):
        if p["image"]:
            show_img(p["image"])
        st.markdown(f"#### {p['name']}")
        st.caption(f"{p['category']}  |  by {seller}  |  ID: {p['id']}")
        if p["price"]:
            st.markdown(f"**💰 {p['price']}**")
        desc = p["description"]
        st.write(desc if len(desc) <= 140 else desc[:140].rstrip() + "...")
        b1, b2 = st.columns(2)
        if p["whatsapp"]:
            msg = quote(f"Hello, I saw your product '{p['name']}' on Free AI Marketing Platform. Is it available?")
            b1.link_button("💬 WhatsApp", f"https://wa.me/{p['whatsapp']}?text={msg}")
        if p["link"]:
            b2.link_button("🔗 Visit link", p["link"])
        st.button("🔍 View details", key=f"vd{p['id']}", on_click=open_product, args=(p["id"],))


def open_product(pid):
    st.query_params["product"] = str(pid)


def close_product():
    if "product" in st.query_params:
        del st.query_params["product"]


def page_showcase(user=None):
    st.header("🌍 Product Showcase")
    st.caption("Products from small businesses and home-based sellers. Contact the seller directly - "
               "this app does not take payments or deliver goods.")
    base = ("SELECT p.*, u.name AS seller, u.business AS business FROM products p "
            "JOIN users u ON u.id = p.user_id WHERE p.active=1 AND u.active=1")

    pid = st.query_params.get("product")
    if pid and str(pid).isdigit():
        p = q(base + " AND p.id=?", (int(pid),), one=True)
        st.button("⬅️ Back to all products", on_click=close_product)
        if not p:
            st.warning("This product is not available.")
        else:
            c1, c2 = st.columns([1, 1])
            with c1:
                if p["image"]:
                    show_img(p["image"])
            with c2:
                st.subheader(p["name"])
                st.caption(f"{p['category']}  |  by {p['business'] or p['seller']}  |  ID: {p['id']}")
                if p["price"]:
                    st.markdown(f"### 💰 {p['price']}")
                st.write(p["description"])
                if p["whatsapp"]:
                    msg = quote(f"Hello, I saw your product '{p['name']}' on Free AI Marketing Platform. Is it available?")
                    st.link_button("💬 Chat on WhatsApp", f"https://wa.me/{p['whatsapp']}?text={msg}")
                if p["link"]:
                    st.link_button("🔗 Visit seller link", p["link"])
                st.caption(f"Share this product: add ?product={p['id']} to the end of the app link.")
        st.divider()
        st.subheader("More products")

    c1, c2 = st.columns([2, 1])
    search = c1.text_input("🔎 Search products", max_chars=60, placeholder="Example: lawn suit, cake, candle")
    cat = c2.selectbox("Category", ["All"] + BUSINESS_CATEGORIES)
    sql, args = base, ()
    if cat != "All":
        sql += " AND p.category=?"
        args = (cat,)
    rows = q(sql + " ORDER BY p.id DESC LIMIT 120", args)
    if search.strip():
        s = search.strip().lower()
        rows = [r for r in rows if s in (r["name"] + " " + r["description"] + " " + r["category"]).lower()]
    if not rows:
        st.info("No products found yet. Be the first to add one!")
        if not user:
            st.write("Create a free account and list your product from the 'My Products' menu.")
        return
    st.write(f"Showing **{len(rows)}** product(s)")
    cols = st.columns(3)
    for i, r in enumerate(rows):
        with cols[i % 3]:
            product_card(r)


def page_my_products(user):
    st.header("📦 My Products")
    st.info("Add your product here. It will be shown in the public Product Showcase so people from all over the "
            "world can see it and contact you on WhatsApp.")
    count = q("SELECT COUNT(*) c FROM products WHERE user_id=?", (user["id"],), one=True)["c"]

    if count >= MAX_PRODUCTS_PER_USER:
        st.warning(f"You reached the limit of {MAX_PRODUCTS_PER_USER} products. Delete an old one to add a new one.")
    else:
        st.subheader("➕ Add a new product")
        with st.form("f_prod_add", clear_on_submit=True):
            name = st.text_input("Product name", max_chars=80)
            c1, c2 = st.columns(2)
            category = c1.selectbox("Category", BUSINESS_CATEGORIES)
            price = c2.text_input("Price (optional)", max_chars=40, placeholder="Example: Rs. 2,500")
            desc = st.text_area("Description (honest details: size, material, delivery city...)", max_chars=800)
            c3, c4 = st.columns(2)
            wa = c3.text_input("WhatsApp number with country code", max_chars=20, placeholder="923001234567")
            link = c4.text_input("Link (Facebook/Instagram/website, optional)", max_chars=200,
                                 placeholder="https://...")
            img = st.file_uploader(f"Product photo (PNG/JPG, under {MAX_IMAGE_MB} MB)", type=["png", "jpg", "jpeg"])
            st.caption("⚠️ The details above will be PUBLIC. Use only photos you own or have permission to use.")
            add = st.form_submit_button("🚀 Publish product")
        if add:
            err, wa_clean = check_product_input(name, desc, wa, link)
            data, img_err = read_image(img)
            if err or img_err:
                st.error(err or img_err)
            else:
                q("""INSERT INTO products(user_id, name, category, price, description, whatsapp, link, image, active, created)
                     VALUES(?,?,?,?,?,?,?,?,1,?)""",
                  (user["id"], name.strip(), category, price.strip(), desc.strip(), wa_clean, link.strip(), data, now()))
                log(user["id"], "product")
                st.success("Your product is now live in the Product Showcase!")

    st.subheader("My published products")
    mine = q("SELECT * FROM products WHERE user_id=? ORDER BY id DESC", (user["id"],))
    if not mine:
        st.write("You have not added any product yet.")
    for p in mine:
        status = "🟢 Visible" if p["active"] else "⚪ Hidden"
        with st.expander(f"{p['name']}  |  {status}  |  ID: {p['id']}"):
            if p["image"]:
                show_img(p["image"])
            nm = st.text_input("Product name", p["name"], key=f"pn{p['id']}", max_chars=80)
            c1, c2 = st.columns(2)
            ct = c1.selectbox("Category", BUSINESS_CATEGORIES,
                              index=BUSINESS_CATEGORIES.index(p["category"]) if p["category"] in BUSINESS_CATEGORIES else 0,
                              key=f"pc{p['id']}")
            pr = c2.text_input("Price", p["price"], key=f"pr{p['id']}", max_chars=40)
            ds = st.text_area("Description", p["description"], key=f"pds{p['id']}", max_chars=800)
            c3, c4 = st.columns(2)
            w = c3.text_input("WhatsApp number", p["whatsapp"], key=f"pw{p['id']}", max_chars=20)
            lk = c4.text_input("Link", p["link"], key=f"pl{p['id']}", max_chars=200)
            new_img = st.file_uploader("Replace photo (optional)", type=["png", "jpg", "jpeg"], key=f"pimg{p['id']}")
            vis = st.checkbox("Show in public showcase", value=bool(p["active"]), key=f"pv{p['id']}")
            b1, b2 = st.columns(2)
            if b1.button("💾 Update product", key=f"pup{p['id']}"):
                err, wa_clean = check_product_input(nm, ds, w, lk)
                data, img_err = read_image(new_img)
                if err or img_err:
                    st.error(err or img_err)
                else:
                    if data is not None:
                        q("UPDATE products SET image=? WHERE id=? AND user_id=?", (data, p["id"], user["id"]))
                    q("""UPDATE products SET name=?, category=?, price=?, description=?, whatsapp=?, link=?, active=?
                         WHERE id=? AND user_id=?""",
                      (nm.strip(), ct, pr.strip(), ds.strip(), wa_clean, lk.strip(), int(vis), p["id"], user["id"]))
                    st.rerun()
            if b2.button("🗑️ Delete product", key=f"pdl{p['id']}"):
                q("DELETE FROM products WHERE id=? AND user_id=?", (p["id"], user["id"]))
                st.rerun()


# ------------------------------------------------------------------
# 6. PAGES - PLANNER, CALENDAR, SAVED CONTENT
# ------------------------------------------------------------------
def page_planner(user):
    st.header("📝 Post Planner")
    st.info("Plan what to post and when. This app will not post for you - it helps you stay organized.")
    with st.form("f_plan", clear_on_submit=True):
        idea = st.text_area("Post idea", max_chars=500)
        c1, c2, c3 = st.columns(3)
        d = c1.date_input("Posting date", value=date.today())
        platform = c2.selectbox("Platform", PLATFORMS)
        status = c3.selectbox("Status", ["Idea", "Planned", "Posted"])
        add = st.form_submit_button("➕ Add to plan")
    if add:
        if not idea.strip():
            st.error("Please write your post idea.")
        else:
            q("INSERT INTO plans(user_id, plan_date, platform, idea, status, created) VALUES(?,?,?,?,?,?)",
              (user["id"], d.isoformat(), platform, idea.strip(), status, now()))
            log(user["id"], "plan")
            st.success("Post added to your plan!")
    st.subheader("My planned posts")
    plans = q("SELECT * FROM plans WHERE user_id=? ORDER BY plan_date", (user["id"],))
    if not plans:
        st.write("No planned posts yet. Add your first idea above.")
    for p in plans:
        with st.expander(f"{p['plan_date']} | {p['platform']} | {p['status']} | {p['idea'][:40]}"):
            idea_e = st.text_area("Idea", p["idea"], key=f"pi{p['id']}", max_chars=500)
            c1, c2, c3 = st.columns(3)
            d_e = c1.date_input("Date", date.fromisoformat(p["plan_date"]), key=f"pd{p['id']}")
            pf_e = c2.selectbox("Platform", PLATFORMS, index=PLATFORMS.index(p["platform"])
                                if p["platform"] in PLATFORMS else 0, key=f"pp{p['id']}")
            sts = ["Idea", "Planned", "Posted"]
            st_e = c3.selectbox("Status", sts, index=sts.index(p["status"]) if p["status"] in sts else 0,
                                key=f"ps{p['id']}")
            b1, b2 = st.columns(2)
            if b1.button("💾 Update", key=f"pu{p['id']}"):
                q("UPDATE plans SET idea=?, plan_date=?, platform=?, status=? WHERE id=? AND user_id=?",
                  (idea_e.strip(), d_e.isoformat(), pf_e, st_e, p["id"], user["id"]))
                st.rerun()
            if b2.button("🗑️ Delete", key=f"pdel{p['id']}"):
                q("DELETE FROM plans WHERE id=? AND user_id=?", (p["id"], user["id"]))
                st.rerun()


def page_calendar(user):
    st.header("📅 Content Calendar")
    today = date.today()
    c1, c2 = st.columns(2)
    year = c1.number_input("Year", 2024, 2100, today.year, step=1)
    month = c2.selectbox("Month", list(range(1, 13)), index=today.month - 1,
                         format_func=lambda m: calendar.month_name[m])
    rows = q("SELECT * FROM plans WHERE user_id=? AND plan_date LIKE ? ORDER BY plan_date",
             (user["id"], f"{int(year)}-{month:02d}-%"))
    by_day = {}
    for r in rows:
        by_day.setdefault(int(r["plan_date"][8:10]), []).append(r)
    cols = st.columns(7)
    for i, name in enumerate(["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"]):
        cols[i].markdown(f"**{name}**")
    for week in calendar.monthcalendar(int(year), month):
        cols = st.columns(7)
        for i, day in enumerate(week):
            if day:
                with cols[i]:
                    st.markdown(f"**{day}**")
                    for p in by_day.get(day, []):
                        st.text(f"{p['platform'][:9]}: {p['idea'][:14]}")
    st.subheader("This month as a list")
    if not rows:
        st.write("No posts planned this month. Add some in the Post Planner.")
        st.button("Go to Post Planner", on_click=go, args=("📝 Post Planner",))
    for r in rows:
        st.write(f"**{r['plan_date']}** - {r['platform']} - {r['status']}")
        st.text(r["idea"])


def page_saved(user):
    st.header("💾 Saved Content")
    items = q("SELECT * FROM content WHERE user_id=? ORDER BY id DESC", (user["id"],))
    if not items:
        st.info("You have no saved content yet. Generate something and click 'Save to my content'.")
        return
    c1, c2 = st.columns(2)
    cat = c1.selectbox("Category", ["All"] + CONTENT_CATEGORIES)
    search = c2.text_input("Search", max_chars=60)
    for it in items:
        if cat != "All" and it["category"] != cat:
            continue
        if search and search.lower() not in (it["title"] + it["body"]).lower():
            continue
        with st.expander(f"{it['title']}  |  {it['category']}  |  {it['created'][:10]}"):
            st.code(it["body"], language=None, wrap_lines=True)
            title_e = st.text_input("Title", it["title"], key=f"st{it['id']}", max_chars=100)
            cat_e = st.selectbox("Category", CONTENT_CATEGORIES,
                                 index=CONTENT_CATEGORIES.index(it["category"])
                                 if it["category"] in CONTENT_CATEGORIES else 0, key=f"sc{it['id']}")
            body_e = st.text_area("Edit text", it["body"], height=200, key=f"sb{it['id']}")
            b1, b2, b3 = st.columns(3)
            if b1.button("💾 Update", key=f"su{it['id']}"):
                q("UPDATE content SET title=?, category=?, body=? WHERE id=? AND user_id=?",
                  (title_e.strip(), cat_e, body_e, it["id"], user["id"]))
                st.rerun()
            if b2.button("🗑️ Delete", key=f"sd{it['id']}"):
                q("DELETE FROM content WHERE id=? AND user_id=?", (it["id"], user["id"]))
                st.rerun()
            b3.download_button("⬇️ Download", it["body"], file_name=f"content_{it['id']}.txt", key=f"sdl{it['id']}")


# ------------------------------------------------------------------
# 7. PAGES - RESOURCES, LEARNING, HELP (guests can see these too)
# ------------------------------------------------------------------
def page_resources(user=None):
    st.header("🧰 Free Resources")
    st.warning("Free plans have limits, and free images/templates have licenses. Always read the license first.")
    rows = q("SELECT * FROM resources ORDER BY category, title")
    cats = sorted({r["category"] for r in rows})
    for c in cats:
        st.subheader(c)
        for r in rows:
            if r["category"] == c:
                st.markdown(f"- [{r['title']}]({r['url']}) - {r['note']}")


def page_learning(user=None):
    st.header("📚 Learning Center")
    st.info("Short, beginner-friendly lessons. Open any lesson to read it.")
    for les in q("SELECT * FROM lessons ORDER BY id"):
        with st.expander(les["title"]):
            st.write(les["body"])


def page_help(user=None):
    st.header("❓ Help and Support")
    t1, t2, t3, t4, t5 = st.tabs(["FAQ", "Contact Support", "Limitations", "Privacy Policy", "Terms & Rules"])
    with t1:
        for question, answer in FAQS:
            with st.expander(question):
                st.write(answer)
    with t2:
        if not user:
            st.info("Please log in to send a message to support.")
        else:
            with st.form("f_support", clear_on_submit=True):
                msg = st.text_area("Describe your problem or report something (you can report a product by its ID)",
                                   max_chars=1000)
                sent = st.form_submit_button("📨 Send")
            if sent:
                if len(msg.strip()) < 5:
                    st.error("Please write a little more.")
                else:
                    q("INSERT INTO reports(user_id, message, created) VALUES(?,?,?)", (user["id"], msg.strip(), now()))
                    st.success("Thank you! The admin will review your message.")
    with t3:
        st.markdown(LIMITATIONS)
    with t4:
        st.markdown(PRIVACY)
    with t5:
        st.markdown(TERMS)


# ------------------------------------------------------------------
# 8. PAGES - DASHBOARD, PROFILE
# ------------------------------------------------------------------
ACTION_LABELS = {"login": "Logged in", "save": "Saved content", "plan": "Added a planned post",
                 "profile": "Updated profile", "password": "Changed password", "product": "Published a product"}


def count_tool(uid, tool):
    return q("SELECT COUNT(*) c FROM activity WHERE user_id=? AND action=?", (uid, f"ai:{tool}"), one=True)["c"]


def page_dashboard(user):
    st.title(f"👋 Welcome, {user['name']}!")
    st.caption(f"{user['business'] or 'Your business'}  |  {user['email']}  |  Role: {user['role']}")
    uid = user["id"]
    plans_total = q("SELECT COUNT(*) c FROM plans WHERE user_id=?", (uid,), one=True)["c"]
    saved_total = q("SELECT COUNT(*) c FROM content WHERE user_id=?", (uid,), one=True)["c"]
    prod_total = q("SELECT COUNT(*) c FROM products WHERE user_id=? AND active=1", (uid,), one=True)["c"]
    m1, m2, m3, m4, m5 = st.columns(5)
    m1.metric("Generated content", count_tool(uid, "content"))
    m2.metric("Generated captions", count_tool(uid, "caption"))
    m3.metric("Planned posts", plans_total)
    m4.metric("Saved items", saved_total)
    m5.metric("Live products", prod_total)

    st.subheader("🔔 Notifications")
    note = get_setting("announcement")
    if note:
        st.info(f"📢 {note}")
    soon = q("SELECT * FROM plans WHERE user_id=? AND status!='Posted' AND plan_date BETWEEN ? AND ? ORDER BY plan_date",
             (uid, date.today().isoformat(), (date.today() + timedelta(days=3)).isoformat()))
    for p in soon:
        st.warning(f"Coming up: {p['plan_date']} on {p['platform']} - {p['idea'][:50]}")
    if not note and not soon:
        st.write("No new notifications.")

    st.subheader("🚀 Quick access")
    tools = ["📦 My Products", "🌍 Product Showcase", "✍️ AI Content Generator", "💬 Caption Generator",
             "#️⃣ Hashtag Generator", "🛍️ Product Marketing", "🎯 Marketing Strategy", "📝 Post Planner"]
    cols = st.columns(4)
    for i, t in enumerate(tools):
        cols[i % 4].button(t, key=f"q{i}", on_click=go, args=(t,))

    left, right = st.columns(2)
    with left:
        st.subheader("📊 Performance overview")
        st.caption("Your activity inside this app. Real social media analytics need your platform accounts.")
        data = {TOOL_NAMES[t]: count_tool(uid, t) for t in TOOL_NAMES}
        if any(data.values()):
            st.bar_chart(data)
        else:
            st.write("Use a tool and your chart will appear here.")
    with right:
        st.subheader("📅 Upcoming posts")
        up = q("SELECT * FROM plans WHERE user_id=? AND plan_date>=? ORDER BY plan_date LIMIT 5",
               (uid, date.today().isoformat()))
        if not up:
            st.write("Nothing planned yet.")
        for p in up:
            st.write(f"**{p['plan_date']}** - {p['platform']}: {p['idea'][:40]}")

    st.subheader("🕒 Recent activities")
    acts = q("SELECT * FROM activity WHERE user_id=? ORDER BY id DESC LIMIT 8", (uid,))
    if not acts:
        st.write("No activity yet.")
    for a in acts:
        label = a["action"]
        if label.startswith("ai:"):
            label = "Used " + TOOL_NAMES.get(label[3:], label[3:])
        st.write(f"- {ACTION_LABELS.get(label, label)}  ({a['created']} UTC)")

    st.subheader("📚 Free learning")
    st.write("New to marketing? Start with the first lesson.")
    st.button("Open Learning Center", on_click=go, args=("📚 Learning Center",))
    st.caption("Need help? Open 'Help and Support' in the menu.")


def page_profile(user):
    st.header("⚙️ Profile Settings")
    t1, t2, t3 = st.tabs(["Profile", "Change Password", "Delete Account"])
    with t1:
        with st.form("f_profile"):
            name = st.text_input("Name", user["name"], max_chars=80)
            business = st.text_input("Business name (shown on your public products)", user["business"], max_chars=80)
            st.text_input("Email (cannot be changed, never shown publicly)", user["email"], disabled=True)
            saved = st.form_submit_button("💾 Save profile")
        if saved:
            if len(name.strip()) < 2:
                st.error("Please enter your name.")
            else:
                q("UPDATE users SET name=?, business=? WHERE id=?", (name.strip(), business.strip(), user["id"]))
                log(user["id"], "profile")
                st.success("Profile updated!")
                st.rerun()
    with t2:
        with st.form("f_pw", clear_on_submit=True):
            old = st.text_input("Current password", type="password")
            new = st.text_input("New password", type="password")
            new2 = st.text_input("Repeat new password", type="password")
            ok = st.form_submit_button("🔑 Change password")
        if ok:
            if not hmac.compare_digest(hash_text(old, user["salt"]), user["pw_hash"]):
                st.error("Current password is wrong.")
            elif new != new2:
                st.error("New passwords do not match.")
            elif not strong_password(new):
                st.error("Password must be at least 8 characters with letters and numbers.")
            else:
                q("UPDATE users SET pw_hash=? WHERE id=?", (hash_text(new, user["salt"]), user["id"]))
                log(user["id"], "password")
                st.success("Password changed!")
    with t3:
        st.error("Deleting your account permanently removes your profile, saved content, plans and products.")
        with st.form("f_del"):
            pw = st.text_input("Enter your password", type="password")
            word = st.text_input("Type DELETE to confirm")
            sure = st.form_submit_button("🗑️ Delete my account")
        if sure:
            if word != "DELETE":
                st.error("Please type DELETE exactly.")
            elif not hmac.compare_digest(hash_text(pw, user["salt"]), user["pw_hash"]):
                st.error("Wrong password.")
            elif user["role"] == "admin" and q("SELECT COUNT(*) c FROM users WHERE role='admin'", one=True)["c"] < 2:
                st.error("You are the only admin. Make another user admin first.")
            else:
                delete_user(user["id"])
                st.session_state.clear()
                st.rerun()


# ------------------------------------------------------------------
# 9. ADMIN PANEL (role is checked again inside the function)
# ------------------------------------------------------------------
def page_admin(user):
    if user["role"] != "admin":
        st.error("You do not have permission to see this page.")
        return
    st.header("🛡️ Admin Panel")
    t1, t2, t3, t4, t5, t6 = st.tabs(["Users", "App Settings", "Activity", "Learning & Resources",
                                      "User Reports", "Products"])
    with t1:
        users = q("SELECT id, name, email, role, active, created FROM users ORDER BY id")
        st.dataframe([dict(u) for u in users])
        emails = {u["email"]: u for u in users}
        pick = st.selectbox("Choose a user", list(emails))
        target = emails[pick]
        c1, c2 = st.columns(2)
        role = c1.selectbox("Role", ["user", "admin"], index=0 if target["role"] == "user" else 1)
        active = c2.checkbox("Account active", value=bool(target["active"]))
        if st.button("Apply changes"):
            if target["id"] == user["id"] and (role != "admin" or not active):
                st.error("You cannot remove your own admin access or disable yourself.")
            else:
                q("UPDATE users SET role=?, active=? WHERE id=?", (role, int(active), target["id"]))
                st.success("Updated.")
                st.rerun()
        confirm = st.checkbox("I understand deleting a user is permanent")
        if st.button("🗑️ Delete this user") and confirm:
            if target["id"] == user["id"]:
                st.error("Use Profile Settings to delete your own account.")
            else:
                delete_user(target["id"])
                st.success("User deleted.")
                st.rerun()
    with t2:
        note = st.text_area("Announcement shown on every dashboard", get_setting("announcement"), max_chars=300)
        off = [t for t in get_setting("disabled_tools").split(",") if t in TOOL_NAMES]
        disabled = st.multiselect("Turn OFF these tools", list(TOOL_NAMES), default=off,
                                  format_func=lambda k: TOOL_NAMES[k])
        if st.button("💾 Save settings"):
            set_setting("announcement", note.strip())
            set_setting("disabled_tools", ",".join(disabled))
            st.success("Settings saved.")
    with t3:
        rows = q("""SELECT a.created, COALESCE(u.email, 'deleted user') AS email, a.action
                    FROM activity a LEFT JOIN users u ON u.id = a.user_id ORDER BY a.id DESC LIMIT 100""")
        st.dataframe([dict(r) for r in rows])
    with t4:
        st.subheader("Add a resource")
        with st.form("f_res", clear_on_submit=True):
            rc = st.text_input("Category", max_chars=40)
            rt = st.text_input("Title", max_chars=80)
            ru = st.text_input("Link (https://...)", max_chars=200)
            rn = st.text_input("Short note", max_chars=150)
            add = st.form_submit_button("Add resource")
        if add:
            if rc.strip() and rt.strip() and ru.startswith(("https://", "http://")):
                q("INSERT INTO resources(category, title, url, note) VALUES(?,?,?,?)",
                  (rc.strip(), rt.strip(), ru.strip(), rn.strip()))
                st.success("Added.")
            else:
                st.error("Fill category, title and a link starting with https://")
        res = q("SELECT * FROM resources ORDER BY category, title")
        if res:
            rmap = {r["id"]: f"{r['category']} - {r['title']}" for r in res}
            rpick = st.selectbox("Delete a resource", list(rmap), format_func=lambda i: rmap[i])
            if st.button("Delete resource"):
                q("DELETE FROM resources WHERE id=?", (rpick,))
                st.rerun()
        st.subheader("Add a lesson")
        with st.form("f_les", clear_on_submit=True):
            lt = st.text_input("Lesson title", max_chars=80)
            lb = st.text_area("Lesson text", max_chars=3000)
            addl = st.form_submit_button("Add lesson")
        if addl:
            if lt.strip() and lb.strip():
                q("INSERT INTO lessons(title, body) VALUES(?,?)", (lt.strip(), lb.strip()))
                st.success("Lesson added.")
            else:
                st.error("Please fill title and text.")
        les = q("SELECT * FROM lessons ORDER BY id")
        if les:
            lmap = {r["id"]: r["title"] for r in les}
            lpick = st.selectbox("Delete a lesson", list(lmap), format_func=lambda i: lmap[i])
            if st.button("Delete lesson"):
                q("DELETE FROM lessons WHERE id=?", (lpick,))
                st.rerun()
    with t5:
        reps = q("""SELECT r.id, r.created, r.status, r.message, COALESCE(u.email,'deleted user') AS email
                    FROM reports r LEFT JOIN users u ON u.id=r.user_id ORDER BY r.id DESC LIMIT 100""")
        if not reps:
            st.write("No reports yet.")
        for r in reps:
            with st.expander(f"{r['created'][:16]} | {r['email']} | {r['status']}"):
                st.text(r["message"])
                if r["status"] == "open" and st.button("Mark as resolved", key=f"rr{r['id']}"):
                    q("UPDATE reports SET status='resolved' WHERE id=?", (r["id"],))
                    st.rerun()
    with t6:
        st.caption("Hide or delete products that break the Terms & Rules.")
        prods = q("""SELECT p.id, p.name, p.category, p.active, p.created, COALESCE(u.email,'deleted user') AS email
                     FROM products p LEFT JOIN users u ON u.id=p.user_id ORDER BY p.id DESC LIMIT 200""")
        if not prods:
            st.write("No products yet.")
        else:
            st.dataframe([dict(r) for r in prods])
            pmap = {r["id"]: f"ID {r['id']} - {r['name']} ({r['email']})" for r in prods}
            ppick = st.selectbox("Choose a product", list(pmap), format_func=lambda i: pmap[i])
            a1, a2, a3 = st.columns(3)
            if a1.button("🙈 Hide product"):
                q("UPDATE products SET active=0 WHERE id=?", (ppick,))
                st.rerun()
            if a2.button("👁️ Show product"):
                q("UPDATE products SET active=1 WHERE id=?", (ppick,))
                st.rerun()
            if a3.button("🗑️ Delete product", key="adm_pdel"):
                q("DELETE FROM products WHERE id=?", (ppick,))
                st.rerun()


# ------------------------------------------------------------------
# 10. GUEST PAGES: Home + Login / Register / Forgot password
# ------------------------------------------------------------------
def go_guest(page):
    st.session_state["nav_guest"] = page


def page_home():
    st.title("🚀 Free AI Marketing Platform")
    st.subheader("Promote your business online - and show your products to the whole world.")
    st.write("Made for small business owners, home-based sellers, students, freelancers and new entrepreneurs.")
    c1, c2, c3, c4 = st.columns(4)
    c1.markdown("**🌍 Product Showcase**\n\nList your product with photo and price. Anyone in the world can see it.")
    c2.markdown("**✍️ AI Content**\n\nCaptions, product descriptions, headlines and more in English or Urdu.")
    c3.markdown("**📅 Planning**\n\nPlan your posts and see them in a calendar.")
    c4.markdown("**📚 Learning**\n\nBeginner lessons and free tools.")
    st.info("100% free and organic. We do not run paid ads and we never charge you. "
            "Free services behind the app have limits - see Help and Support.")
    b1, b2 = st.columns(2)
    b1.button("🌍 Browse products", on_click=go_guest, args=("🌍 Product Showcase",))
    b2.button("Create your free account", on_click=go_guest, args=("🔐 Login / Register",))
    st.subheader("Features you will get")
    st.markdown("- Public product showcase with photos and WhatsApp contact button\n"
                "- AI content, caption, hashtag and product tools\n- Free marketing strategy generator\n"
                "- Design ideas and free design resources\n- Post planner and content calendar\n"
                "- Save, edit and download your content\n- Learning Center and Free Resources")


def page_auth():
    st.header("🔐 Login / Register")
    t1, t2, t3 = st.tabs(["Login", "Register", "Forgot Password"])
    with t1:
        with st.form("f_login"):
            email = st.text_input("Email")
            pw = st.text_input("Password", type="password")
            ok = st.form_submit_button("Login")
        if ok:
            user, err = check_login(email, pw)
            if err:
                st.error(err)
            else:
                st.session_state["uid"] = user["id"]
                log(user["id"], "login")
                st.rerun()
    with t2:
        with st.form("f_reg"):
            name = st.text_input("Full name", max_chars=80)
            email = st.text_input("Email ", max_chars=120)
            pw = st.text_input("Password (8+ characters, letters and numbers)", type="password")
            pw2 = st.text_input("Repeat password", type="password")
            question = st.selectbox("Security question (used if you forget your password)", SECURITY_QUESTIONS)
            answer = st.text_input("Your answer", max_chars=80)
            agree = st.checkbox("I agree to the Terms & Rules and Privacy Policy (see Help and Support)")
            ok = st.form_submit_button("Create account")
        if ok:
            if pw != pw2:
                st.error("Passwords do not match.")
            elif not agree:
                st.error("Please accept the Terms & Rules and Privacy Policy.")
            else:
                err = register_user(name, email, pw, question, answer)
                if err:
                    st.error(err)
                else:
                    st.success("Account created! Please go to the Login tab.")
    with t3:
        st.caption("Email reset is not available in the free version, so we use your security question.")
        with st.form("f_forgot"):
            email = st.text_input("Your email", key="fe")
            answer = st.text_input("Answer to your security question", key="fa")
            new = st.text_input("New password", type="password", key="fp")
            ok = st.form_submit_button("Reset password")
        if ok:
            user = q("SELECT * FROM users WHERE email=?", (email.strip().lower(),), one=True)
            if user and user["locked_until"] and user["locked_until"] > now():
                st.error(f"Too many attempts. Try again after {LOCK_MINUTES} minutes.")
            elif user and hmac.compare_digest(hash_text(answer.strip().lower(), user["salt"]), user["answer_hash"]):
                if not strong_password(new):
                    st.error("Password must be at least 8 characters with letters and numbers.")
                else:
                    q("UPDATE users SET pw_hash=?, failed=0, locked_until='' WHERE id=?",
                      (hash_text(new, user["salt"]), user["id"]))
                    st.success("Password reset! Please log in.")
            else:
                if user:
                    register_failure(user)
                st.error("Email or answer is not correct.")
        st.caption("Your security question is one of the 4 questions shown in the Register tab. "
                   "Answers are not case sensitive.")


# ------------------------------------------------------------------
# 11. MAIN: sidebar menu and page routing
# ------------------------------------------------------------------
USER_PAGES = {
    "🏠 Dashboard": page_dashboard,
    "🌍 Product Showcase": page_showcase,
    "📦 My Products": page_my_products,
    "✍️ AI Content Generator": page_content,
    "💬 Caption Generator": page_caption,
    "#️⃣ Hashtag Generator": page_hashtag,
    "🛍️ Product Marketing": page_product,
    "🎯 Marketing Strategy": page_strategy,
    "📝 Post Planner": page_planner,
    "📅 Content Calendar": page_calendar,
    "🎨 Design Ideas": page_design,
    "💾 Saved Content": page_saved,
    "🧰 Free Resources": page_resources,
    "📚 Learning Center": page_learning,
    "⚙️ Profile Settings": page_profile,
    "❓ Help and Support": page_help,
    "🛡️ Admin Panel": page_admin,
}
GUEST_PAGES = ["🏠 Home", "🌍 Product Showcase", "📚 Learning Center", "🧰 Free Resources",
               "❓ Help and Support", "🔐 Login / Register"]

THEME_CSS = """
<style>
/* ---------- Professional light theme: dark text on white cards ---------- */
:root { color-scheme: light; }

[data-testid="stAppViewContainer"] { background: #F3F6FB; color: #1B2433; }
[data-testid="stHeader"] { background: #FFFFFF; border-bottom: 1px solid #E2E8F2; }
[data-testid="stMain"] { background: transparent; }
.block-container { padding-top: 2.2rem; padding-bottom: 3rem; max-width: 1200px; }

/* Text in the main area = dark */
[data-testid="stMain"] h1, [data-testid="stMain"] h2, [data-testid="stMain"] h3,
[data-testid="stMain"] h4, [data-testid="stMain"] h5 { color: #0B1F3A !important; letter-spacing: -0.3px; }
[data-testid="stMain"] p, [data-testid="stMain"] li, [data-testid="stMain"] label,
[data-testid="stMain"] span, [data-testid="stMain"] div[data-testid="stMarkdownContainer"] { color: #1B2433; }
[data-testid="stCaptionContainer"], [data-testid="stCaptionContainer"] * { color: #5B6B84 !important; }
[data-testid="stMain"] a { color: #1F5FD0; }

/* Sidebar = deep navy with light text */
[data-testid="stSidebar"] { background: linear-gradient(180deg, #0B1F3A 0%, #13305C 100%); }
[data-testid="stSidebar"] *, [data-testid="stSidebar"] label, [data-testid="stSidebar"] p,
[data-testid="stSidebar"] span, [data-testid="stSidebar"] h1 { color: #F1F5FF !important; }

/* White cards (forms, expanders, tabs, product cards, metrics) */
[data-testid="stForm"], [data-testid="stExpander"], [class*="st-key-prod_"] {
    background: #FFFFFF; border: 1px solid #D9E2F1; border-radius: 14px;
    box-shadow: 0 2px 10px rgba(15, 40, 90, 0.06);
}
[data-testid="stForm"] { padding: 1.1rem; }
[data-testid="stExpander"] { overflow: hidden; }
[data-testid="stExpander"] summary, [data-testid="stExpander"] summary * { color: #0B1F3A !important; }
[class*="st-key-prod_"] { padding: 0.9rem; }
[data-testid="stMetric"] { background: #FFFFFF; border: 1px solid #D9E2F1; border-radius: 14px; padding: 14px;
    box-shadow: 0 2px 10px rgba(15, 40, 90, 0.06); }
[data-testid="stMetricLabel"], [data-testid="stMetricLabel"] * { color: #44546F !important; }
[data-testid="stMetricValue"], [data-testid="stMetricValue"] * { color: #1F5FD0 !important; }

/* Tabs */
button[data-baseweb="tab"] p { color: #44546F !important; font-weight: 600; }
button[data-baseweb="tab"][aria-selected="true"] p { color: #1F5FD0 !important; }

/* Input boxes: white box = BLACK text */
input, textarea, [data-baseweb="select"] > div, [data-baseweb="input"], [data-baseweb="textarea"] {
    background-color: #FFFFFF !important; color: #111827 !important;
    border-color: #C5D1E5 !important; border-radius: 10px !important;
}
input, textarea, [data-baseweb="select"] *, [data-baseweb="input"] input { color: #111827 !important; }
input::placeholder, textarea::placeholder { color: #8A97AB !important; opacity: 1; }
input:disabled { color: #5B6B84 !important; -webkit-text-fill-color: #5B6B84 !important; }
[data-testid="stTextInput"] label, [data-testid="stTextArea"] label, [data-testid="stSelectbox"] label,
[data-testid="stMultiSelect"] label, [data-testid="stNumberInput"] label, [data-testid="stDateInput"] label,
[data-testid="stFileUploader"] label, [data-testid="stCheckbox"] label, [data-testid="stSlider"] label {
    color: #1B2433 !important; }

/* Dropdown lists (white popup = black text) */
[data-baseweb="popover"], [data-baseweb="popover"] ul, [data-baseweb="popover"] li,
[data-baseweb="menu"], [data-baseweb="calendar"] { background: #FFFFFF !important; }
[data-baseweb="popover"] *, [data-baseweb="menu"] *, [data-baseweb="calendar"] * { color: #111827 !important; }
[data-baseweb="popover"] li:hover { background: #EAF1FF !important; }
[data-baseweb="tag"] { background: #E3ECFF !important; }
[data-baseweb="tag"] * { color: #0B1F3A !important; }

/* File uploader */
[data-testid="stFileUploaderDropzone"] { background: #F7FAFF !important; border: 1px dashed #9DB2D6; }
[data-testid="stFileUploaderDropzone"] *, [data-testid="stFileUploaderFile"] * { color: #1B2433 !important; }

/* Code / copy boxes */
[data-testid="stCode"], [data-testid="stCode"] pre, [data-testid="stCode"] code, pre, code {
    background: #F1F5FB !important; color: #111827 !important; }

/* Alerts (info / success / warning / error): dark text */
[data-testid="stAlert"] { border-radius: 12px; }
[data-testid="stAlert"] *, [data-testid="stAlertContainer"] * { color: #1B2433 !important; }

/* Buttons: blue with white text */
.stButton > button, .stFormSubmitButton > button, .stDownloadButton > button,
[data-testid="stLinkButton"] a {
    background: linear-gradient(100deg, #1F5FD0 0%, #3B82F6 100%); border: 0; border-radius: 10px;
    font-weight: 650; padding: 0.5rem 1rem; transition: all 0.2s ease; text-decoration: none;
}
[data-testid="stMain"] .stButton > button *, [data-testid="stMain"] .stFormSubmitButton > button *,
[data-testid="stMain"] .stDownloadButton > button *, [data-testid="stMain"] [data-testid="stLinkButton"] a *,
[data-testid="stSidebar"] .stButton > button * { color: #FFFFFF !important; }
.stButton > button:hover, .stFormSubmitButton > button:hover, .stDownloadButton > button:hover,
[data-testid="stLinkButton"] a:hover {
    background: linear-gradient(100deg, #174DAB 0%, #2F6FE0 100%); border: 0;
    box-shadow: 0 5px 18px rgba(31, 95, 208, 0.30); transform: translateY(-1px);
}

hr { border-color: #D9E2F1; }
[data-testid="stImage"] img { border-radius: 10px; }
[data-testid="stVegaLiteChart"], [data-testid="stArrowVegaLiteChart"] {
    background: #FFFFFF; border: 1px solid #D9E2F1; border-radius: 14px; padding: 8px; }

@media (max-width: 768px) { .block-container { padding: 1.2rem 1rem 2rem 1rem; } }
</style>
"""


def main():
    st.set_page_config(page_title="Free AI Marketing Platform", page_icon="🚀", layout="wide")
    st.markdown(THEME_CSS, unsafe_allow_html=True)

    init_db()
    user = current_user()

    with st.sidebar:
        st.title("🚀 Marketing Platform")
        if user:
            st.caption(f"Hello, {user['name']}")
            options = [p for p in USER_PAGES if p != "🛡️ Admin Panel" or user["role"] == "admin"]
            options.append("🚪 Logout")
            page = st.radio("Menu", options, key="nav_user")
        else:
            st.caption("Guest")
            # A shared product link (?product=ID) opens the showcase for visitors
            if st.query_params.get("product") and "nav_guest" not in st.session_state:
                st.session_state["nav_guest"] = "🌍 Product Showcase"
            page = st.radio("Menu", GUEST_PAGES, key="nav_guest")

    if user:
        if page == "🚪 Logout":
            st.session_state.clear()
            st.rerun()
        USER_PAGES[page](user)
    else:
        if page == "🏠 Home":
            page_home()
        elif page == "🌍 Product Showcase":
            page_showcase()
        elif page == "📚 Learning Center":
            page_learning()
        elif page == "🧰 Free Resources":
            page_resources()
        elif page == "❓ Help and Support":
            page_help()
        else:
            page_auth()
    st.sidebar.caption("AI can make mistakes. Check before posting.")


main()

          





   
   
