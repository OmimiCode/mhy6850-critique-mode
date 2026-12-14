"""Critique Mode prototype (MHY6850 Module 4), Streamlit version.

One core flow: a junior UI designer states intent, gets an honest, rule-cited
critique of a sign-up screen, revises the screen, and asks again.
The AI is real: a vision model on OpenRouter reads the rendered screen plus the
layer specs a design tool would export. Nothing is scripted.
"""
import base64
import io
import json
import os
import time

import streamlit as st
from openai import OpenAI
from PIL import Image, ImageDraw, ImageFont

st.set_page_config(page_title="Critique Mode prototype", layout="wide")


def secret(name, default=None):
    try:
        return st.secrets[name]
    except Exception:
        return os.environ.get(name, default)


MODEL = secret("CRITIQUE_MODEL", "openai/gpt-4o-mini")
client = OpenAI(base_url="https://openrouter.ai/api/v1", api_key=secret("OPENROUTER_API_KEY", "missing"))

DESIGN_SYSTEM = (
    "Team design system: spacing uses an 8-point scale (8, 16, 24, 32 px). "
    "Body text must meet WCAG 2.2 AA contrast (4.5:1 on its background). "
    "Interactive targets must be at least 24 x 24 px (WCAG 2.2 SC 2.5.8); the team prefers 44 px. "
    "Primary brand colour: #1F4FD8."
)
TEXT_COLOURS = ["#A8A8A8", "#9E9E9E", "#767676", "#595959", "#333333"]
BRAND = {"Brand blue": "#1F4FD8", "Green": "#13804B", "Purple": "#6B3FD4"}

SYSTEM = f"""You are Critique Mode, a design-critique assistant inside ChatGPT for junior UI designers.
Your job is to help the designer find and understand the most important problems, not to make them feel good.

Rules:
- Never praise without a specific reason. No generic words like clean, modern, intuitive, sleek.
- Judge the screen against the designer's stated intent AND the team design system below.
- Report at most 3 blockers, ranked by impact on the user. If fewer than 3 real problems exist, report fewer. Do not invent problems.
- Start with a section "### Your worry" that answers the designer's stated worry directly in 2 to 3 sentences, even if it is not one of the blockers.
- For each blocker give: what is wrong, the exact rule it breaks, why it matters for THIS user, a concrete fix, and a confidence level with one short reason.
- Cite rules exactly. WCAG 2.2 SC 1.4.3 requires 4.5:1 contrast for body text. WCAG 2.2 SC 2.5.8 requires targets of at least 24 x 24 px; 44 px is the TEAM's preference, not a WCAG AA requirement, so say so if you mention it. Spacing values come from the team's 8-point scale.
- Confidence means: High = measured directly against a written rule in the specs; Medium = a judgment about this user that a reasonable designer could dispute; Low = a guess because the screenshot cannot show it. Measured rule failures are always High.
- Frame every finding as a fix, in plain language. Explain any design term the first time you use it.
- Do not change your verdict just because the designer disagrees; change it only if they give new information.
- End with a section "What I can't judge from a screenshot" listing what you cannot see (flows, states, real content, user research).
- Then ask ONE question: "Defend one choice:" naming one decision the designer should be able to justify.

{DESIGN_SYSTEM}

Use Markdown with these headings in this order: ### Your worry, ### Blockers, ### What I can't judge from a screenshot, ### Defend one choice. Under the last heading, write only the question."""


def font(size, bold=False):
    try:
        return ImageFont.truetype("DejaVuSans-Bold.ttf" if bold else "DejaVuSans.ttf", size)
    except OSError:
        return ImageFont.load_default(size=size)


def contrast(hex_fg, hex_bg="#FFFFFF"):
    def lum(h):
        c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
        c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
        return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]
    a, b = sorted([lum(hex_fg), lum(hex_bg)], reverse=True)
    return round((a + 0.05) / (b + 0.05), 2)


def render(body_colour, target, gap, radius, headline, button_colour):
    W, H = 390, 640
    im = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(im)
    y = 40
    d.text((24, y), "Fieldnote", font=font(16, True), fill="#111111")
    y += 48
    d.text((24, y), "Create your account", font=font(headline, True), fill="#111111")
    y += headline + 14
    d.multiline_text((24, y), "Save notes from every site visit\nand share them with your team.",
                     font=font(15), fill=body_colour, spacing=6)
    y += 64
    for label in ["Full name", "Work email", "Password"]:
        d.text((24, y), label, font=font(13, True), fill="#222222")
        y += 22
        d.rounded_rectangle((24, y, W - 24, y + 48), radius=6, outline="#BDBDBD", width=2)
        y += 48 + gap
    y += 6
    d.rectangle((24, y, 24 + target, y + target), outline="#555555", width=2)
    d.text((24 + target + 10, y + max(0, (target - 15) // 2)),
           "I agree to the Terms and Privacy Policy", font=font(13), fill=body_colour)
    y += max(target, 18) + 28
    d.rounded_rectangle((24, y, W - 24, y + 52), radius=radius, fill=BRAND[button_colour])
    t = "Create account"
    tw = d.textlength(t, font=font(17, True))
    d.text(((W - tw) / 2, y + 15), t, font=font(17, True), fill="white")
    y += 52 + 24
    d.text((24, y), "Already have an account? Log in", font=font(14), fill=body_colour)
    return im


def specs(body_colour, target, gap, radius, headline, button_colour):
    return {
        "screen": "Mobile sign-up, 390 x 640 px",
        "body_text": {"colour": body_colour, "size_px": 15, "background": "#FFFFFF",
                      "contrast_ratio": contrast(body_colour)},
        "terms_checkbox": {"tap_target_px": [target, target]},
        "vertical_gap_between_form_fields_px": gap,
        "primary_button": {"colour": BRAND[button_colour], "corner_radius_px": radius, "height_px": 52},
        "headline": {"size_px": headline, "colour": "#111111"},
    }


def to_data_url(im):
    buf = io.BytesIO()
    im.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()


if "log" not in st.session_state:
    st.session_state.log = []
    st.session_state.out = ""

st.title("Critique Mode")
st.caption("Get an honest critique of your screen, then improve it. "
           "Prototype for a class project: do not type real client or personal information.")

left, right = st.columns([1, 1])
with right:
    st.subheader("1. Before you ask for feedback")
    who = st.text_input("Who is this screen for?", placeholder="e.g. field engineers signing up on site")
    worry = st.text_input("What worries you about it?", placeholder="e.g. whether the form feels too long")
    ask = st.button("Get critique", type="primary")
    out_box = st.container()
    st.subheader("2. Revise your screen")
    st.write("Change anything you think needs fixing, then press **Get critique** again.")
    body_colour = st.selectbox("Body text colour", TEXT_COLOURS, index=1)
    target = st.selectbox("Terms checkbox size (px)", [16, 20, 24, 32, 44], index=0)
    gap = st.selectbox("Gap between form fields (px)", [8, 13, 16, 24], index=1)
    radius = st.selectbox("Button corner radius (px)", [4, 8, 16, 26], index=1)
    headline = st.selectbox("Headline size (px)", [20, 24, 28], index=1)
    button_colour = st.selectbox("Button colour", list(BRAND), index=0)

settings = (body_colour, target, gap, radius, headline, button_colour)
im = render(*settings)
with left:
    st.image(im, caption="Your screen", width=390)

if ask:
    if not who.strip() or not worry.strip():
        st.session_state.out = ("**Before I critique anything:** tell me who this screen is for and what "
                                "worries you about it. Your answer is what I judge the screen against.")
    else:
        sp = specs(*settings)
        user = (f"Who this screen is for: {who}\nWhat worries me about it: {worry}\n\n"
                f"Layer specs exported from the design file:\n{json.dumps(sp, indent=2)}")
        t0 = time.time()
        with st.spinner("Reviewing your screen..."):
            try:
                r = client.chat.completions.create(
                    model=MODEL, temperature=0.3,
                    messages=[{"role": "system", "content": SYSTEM},
                              {"role": "user", "content": [
                                  {"type": "text", "text": user},
                                  {"type": "image_url", "image_url": {"url": to_data_url(im)}}]}])
                out = r.choices[0].message.content
            except Exception as e:
                out = f"**The AI could not be reached** ({type(e).__name__}). Tell the facilitator."
        st.session_state.out = out
        st.session_state.log.append({"t": time.strftime("%H:%M:%S"), "round": len(st.session_state.log) + 1,
                                     "seconds": round(time.time() - t0, 1), "who": who, "worry": worry,
                                     "specs": sp, "critique": out})

with out_box:
    if st.session_state.out:
        st.markdown(st.session_state.out)

st.divider()
with st.expander("Facilitator: session log (download after the test)"):
    log_json = json.dumps(st.session_state.log, indent=2)
    st.download_button("Download log (JSON)", log_json, file_name="session_log.json", mime="application/json")
    st.code(log_json, language="json")
    if st.button("Start a new session (clears the log)"):
        st.session_state.log = []
        st.session_state.out = ""
        st.rerun()
