# Critique Mode prototype (MHY6850 Module 4)

One core flow for testing: a junior UI designer states who a sign-up screen is for and what worries them, gets an honest, rule-cited critique from a vision model, revises the screen with the controls, and asks again.

- Runs on Streamlit Community Cloud. Entry file: `streamlit_app.py`.
- Model: `openai/gpt-4o-mini` via OpenRouter (override with the `CRITIQUE_MODEL` secret).
- Secret required: `OPENROUTER_API_KEY`.
- The screen starts with three planted problems for testing. The answer key stays with the facilitator.
