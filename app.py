import os, io, time
import pandas as pd
import streamlit as st

# ---- Secrets → ENV bridge ----
try:
    os.environ.setdefault("OPENAI_API_KEY", st.secrets.get("OPENAI_API_KEY",""))
except Exception:
    pass

st.set_page_config(page_title="CaptionFlow — Social Calendar", page_icon="✍️", layout="wide")
st.title("✍️ CaptionFlow — 7–30 Day Social Caption Calendar")
st.caption("Niche + tone → daily Hooks, Captions (≤140 chars) & ≤5 Hashtags. Roman Urdu + English mix. TXT/CSV export.")

# ---------------- OpenAI helper ----------------
def ai_text(prompt: str, system: str = "", temperature: float = 0.6, max_tokens: int = 1600):
    key = os.getenv("OPENAI_API_KEY") or st.session_state.get("OPENAI_API_KEY","")
    if not key:
        return None, "Missing OPENAI_API_KEY"
    try:
        from openai import OpenAI, RateLimitError
        client = OpenAI(api_key=key)
        delay, last = 1.0, None
        for _ in range(5):
            try:
                r = client.chat.completions.create(
                    model="gpt-4o-mini",
                    messages=[{"role":"system","content":system},{"role":"user","content":prompt}],
                    temperature=temperature, max_tokens=max_tokens
                )
                return (r.choices[0].message.content or "").strip(), None
            except RateLimitError as e:
                last = str(e); time.sleep(delay); delay = min(delay*1.8, 12)
        return None, last or "Rate limited"
    except Exception as e:
        return None, str(e)

def fallback_plan(niche: str, days: int, tone: str, lang_mode: str):
    rows = []
    for d in range(1, days+1):
        hook = f"{niche} Tip #{d}"
        cap  = f"{niche} lovers, yeh idea try karein! Simple & effective. ({tone})"
        if lang_mode == "English only":
            cap = f"{niche} lovers, try this simple & effective idea. ({tone})"
        tags = "#"+niche.lower().replace(" ","") + " #tips #daily"
        rows.append({"day": d, "hook": hook, "caption": cap[:140], "hashtags": tags})
    return rows

def best_time_suggestions(audience: str):
    return [
        "Mon–Thu: 12–2 PM or 6–8 PM",
        "Fri: 1–3 PM (casual scroll time)",
        "Sat–Sun: 11 AM–1 PM",
        f"Audience tweak: if {audience or 'your audience'} is students → evenings; professionals → lunch/evening."
    ]

# ---------------- Sidebar ----------------
with st.sidebar:
    st.header("Settings")
    st.session_state["OPENAI_API_KEY"] = st.text_input("OPENAI_API_KEY (optional)", os.getenv("OPENAI_API_KEY",""), type="password")
    tone = st.selectbox("Tone", ["Friendly","Premium","Funny","Bold","Caring"], index=0)
    lang_mode = st.selectbox("Language", ["Mix (Roman Urdu + English)","English only"], index=0)
    st.caption("Tip: Button ko spam na karein (rate limit).")

# ---------------- Inputs ----------------
colA, colB = st.columns([2,1])
with colA:
    niche = st.text_input("Niche / Business*", placeholder="e.g., Salon, Dental Clinic, Fashion Boutique")
    audience = st.text_input("Audience (optional)", placeholder="e.g., students, moms, sneakerheads")
    days = st.slider("Days", 7, 30, 14)
with colB:
    include_cta = st.checkbox("Include CTA line", True)
    include_offer = st.text_input("Offer highlight (optional)", "10% OFF this week")
    include_ug = st.checkbox("Include user-generated content ideas", True)

# ---------------- Generate ----------------
if st.button("📅 Build Calendar", type="primary", use_container_width=True):
    if not niche.strip():
        st.error("Please enter a niche/business."); st.stop()

    extras = []
    extras.append(f"Language: {'Roman Urdu + English mix' if lang_mode.startswith('Mix') else 'English only'}.")
    if include_cta: extras.append("Include a short CTA where natural.")
    if include_offer.strip(): extras.append(f"Consider offer: {include_offer.strip()}.")
    if include_ug: extras.append("Add ideas that invite UGC (ask a question, poll, before/after).")

    prompt = f"""
Create EXACTLY {days} daily posts for a {niche} brand targeting {audience or 'general audience'}.
Each day must have: Hook, Caption (<=140 chars), Hashtags (<=5).
Tone: {tone}. {' '.join(extras)}

Format strictly as table-like text, one day per line:
Day X | Hook: ... | Caption: ... | Hashtags: #tag1 #tag2 #tag3
Avoid long paragraphs. Keep captions crisp and scroll-stopping.
""".strip()

    with st.spinner("Generating…"):
        text, err = ai_text(prompt, system="You are a social media strategist for SMBs in Pakistan.")
    rows = []
    if err or not text:
        st.info(f"AI fallback used: {err or 'no content'}")
        rows = fallback_plan(niche, days, tone, lang_mode)
    else:
        for line in [l.strip() for l in text.splitlines() if l.strip()]:
            try:
                parts = [p.strip() for p in line.split("|")]
                dpart = parts[0]; d = int(''.join(ch for ch in dpart if ch.isdigit()) or "0") or len(rows)+1
                hook = next((p.split(":",1)[1].strip() for p in parts if p.lower().startswith("hook")), "")
                cap  = next((p.split(":",1)[1].strip() for p in parts if p.lower().startswith("caption")), "")
                tags = next((p.split(":",1)[1].strip() for p in parts if p.lower().startswith("hashtags")), "")
                rows.append({"day": d, "hook": hook, "caption": cap[:140], "hashtags": tags})
            except Exception:
                if line.lower().startswith("day"):
                    try:
                        d = int(''.join(ch for ch in line.split()[1] if ch.isdigit()) or len(rows)+1)
                    except:
                        d = len(rows)+1
                    rows.append({"day": d, "hook": "", "caption": line[:140], "hashtags": ""})

        if len(rows) < days:
            rows.extend(fallback_plan(niche, days-len(rows), tone, lang_mode))

    df = pd.DataFrame(rows).sort_values("day")
    st.success(f"Generated {len(df)} days of content.")
    st.dataframe(df, use_container_width=True)

    with st.expander("🕒 Suggested posting times"):
        for t in best_time_suggestions(audience):
            st.write("• " + t)

    txt_lines = [f"Day {r.day}: {r.hook}\n{r.caption}\n{r.hashtags}\n" for r in df.itertuples()]
    st.download_button("⬇️ Download TXT", "\n".join(txt_lines).encode("utf-8"), "captionflow.txt", "text/plain")

    buf = io.BytesIO()
    df.to_csv(buf, index=False, encoding="utf-8")
    st.download_button("⬇️ Download CSV", buf.getvalue(), "captionflow.csv", "text/csv")

st.markdown("---")
st.caption("Note: This MVP generates content only. Auto-scheduling can be added later via Buffer/Later APIs.")
