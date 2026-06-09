import os

import requests
import streamlit as st
from dotenv import dotenv_values, set_key


st.set_page_config(page_title="LinkedIn Post Agent", layout="centered")
st.title("LinkedIn Post Agent")

env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".env"))
if not os.path.exists(env_path):
    env_path = os.path.abspath(os.path.join(os.path.dirname(__file__), ".env"))

config = dotenv_values(env_path) if os.path.exists(env_path) else {}
current_gemini_key = config.get("GEMINI_API_KEY", "")
current_openai_key = config.get("OPENAI_API_KEY", "")
current_tavily_key = config.get("TAVILY_API_KEY", "")
current_provider = config.get("LLM_PROVIDER", "gemini")
current_linkedin_token = config.get("LINKEDIN_ACCESS_TOKEN", "")
current_linkedin_urn = config.get("LINKEDIN_URN", "")
current_linkedin_profile_url = config.get("LINKEDIN_PROFILE_URL", "")

st.sidebar.title("API Settings")
st.sidebar.write("Configure your LLM provider and API keys below.")

provider = st.sidebar.selectbox(
    "LLM Provider",
    options=["gemini", "openai"],
    index=0 if current_provider.lower() == "gemini" else 1,
)

gemini_key = st.sidebar.text_input(
    "Gemini API Key",
    value=current_gemini_key,
    type="password",
    help="Enter your Google Gemini API key.",
)

openai_key = st.sidebar.text_input(
    "OpenAI API Key",
    value=current_openai_key,
    type="password",
    help="Enter your OpenAI API key.",
)

st.sidebar.write("---")
st.sidebar.write("**Web Search**")
tavily_key = st.sidebar.text_input(
    "Tavily API Key",
    value=current_tavily_key,
    type="password",
    help="Enter your Tavily API key.",
)

st.sidebar.write("---")
st.sidebar.write("**LinkedIn Credentials**")
linkedin_token = st.sidebar.text_input(
    "Access Token",
    value=current_linkedin_token,
    type="password",
    help="Enter your LinkedIn member access token.",
)

linkedin_urn = st.sidebar.text_input(
    "LinkedIn URN",
    value=current_linkedin_urn,
    placeholder="e.g. urn:li:person:XXXXXXXX",
    help="Enter your LinkedIn Person URN.",
)

linkedin_profile_url = st.sidebar.text_input(
    "LinkedIn Profile URL",
    value=current_linkedin_profile_url,
    placeholder="e.g. https://www.linkedin.com/in/your-username/",
    help="Used in success messages after posting.",
)

if st.sidebar.button("Save Settings"):
    try:
        set_key(env_path, "LLM_PROVIDER", provider)
        set_key(env_path, "GEMINI_API_KEY", gemini_key.strip())
        set_key(env_path, "OPENAI_API_KEY", openai_key.strip())
        set_key(env_path, "TAVILY_API_KEY", tavily_key.strip())
        set_key(env_path, "LINKEDIN_ACCESS_TOKEN", linkedin_token.strip())
        set_key(env_path, "LINKEDIN_URN", linkedin_urn.strip())
        set_key(env_path, "LINKEDIN_PROFILE_URL", linkedin_profile_url.strip())
        st.sidebar.success("Settings saved successfully.")
        st.rerun()
    except Exception as exc:
        st.sidebar.error(f"Error saving to .env: {exc}")

is_empty_gemini = not gemini_key.strip()
is_empty_openai = not openai_key.strip()
is_empty_tavily = not tavily_key.strip()
is_empty_linkedin = not linkedin_token.strip() or not linkedin_urn.strip()

if provider == "gemini" and is_empty_gemini:
    st.warning("Gemini API key is empty. Please enter your key in the sidebar.")
elif provider == "openai" and is_empty_openai:
    st.warning("OpenAI API key is empty. Please enter your key in the sidebar.")

if is_empty_linkedin:
    st.warning(
        "LinkedIn credentials are not configured. Please enter your LinkedIn Access Token and Person URN in the sidebar."
    )

user_prompt = st.text_area(
    "What should your LinkedIn post say?",
    height=200,
    placeholder="e.g. Discussing the importance of modular architecture in AI agents...",
)

with st.expander("Customize Post Style and Context", expanded=True):
    col1, col2 = st.columns(2)
    with col1:
        tone = st.selectbox(
            "Tone / Style",
            options=[
                "Professional",
                "Educational/Informative",
                "Casual/Conversational",
                "Storytelling",
            ],
        )
        post_length = st.selectbox("Length", options=["Medium", "Short", "Long"])
    with col2:
        emoji_style = st.selectbox(
            "Emoji Usage",
            options=["Standard", "Sparingly", "None"],
        )
        include_hashtags = st.selectbox("Include Hashtags", options=["Yes", "No"])

    web_search = st.checkbox(
        "Enable Web Search (retrieve latest web info for accuracy)",
        value=False,
    )

if web_search and is_empty_tavily:
    st.warning(
        "Tavily API key is required when Web Search is enabled. Please enter it in the sidebar."
    )

button_disabled = False
if provider == "gemini" and is_empty_gemini:
    button_disabled = True
elif provider == "openai" and is_empty_openai:
    button_disabled = True
elif is_empty_linkedin:
    button_disabled = True
elif web_search and is_empty_tavily:
    button_disabled = True

if st.button("Generate and Post to LinkedIn", disabled=button_disabled):
    if not user_prompt.strip():
        st.warning("Please enter a post idea.")
    else:
        with st.spinner("Generating and posting to LinkedIn..."):
            try:
                ports = [8080, 8000]
                response = None
                conn_err = None
                for port in ports:
                    try:
                        response = requests.post(
                            f"http://localhost:{port}/generate_and_post",
                            json={
                                "user_prompt": user_prompt.strip(),
                                "tone": tone,
                                "post_length": post_length,
                                "emoji_style": emoji_style,
                                "include_hashtags": include_hashtags,
                                "web_search": web_search,
                            },
                            timeout=60,
                        )
                        break
                    except requests.exceptions.ConnectionError as exc:
                        conn_err = exc
                        continue

                if response is None:
                    raise conn_err or Exception(
                        "Could not connect to the backend server on port 8080 or 8000."
                    )

                if response.status_code == 200:
                    data = response.json()
                    if data["status"] == "success":
                        st.success("Post published successfully.")
                        st.markdown(
                            f"[View it on LinkedIn]({data['url']})",
                            unsafe_allow_html=True,
                        )
                    else:
                        st.error(f"Failed: {data.get('message', 'Unknown error')}")
                else:
                    st.error(f"Server error: {response.status_code}")
            except Exception as exc:
                st.exception(f"Exception: {exc}")
