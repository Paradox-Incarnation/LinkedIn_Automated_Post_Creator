# AlaskaAI - Post From Your Whatsapp

AlaskaAI - Post From Your Whatsapp is a Python application that generates professional LinkedIn posts with an LLM and publishes approved content to LinkedIn. It includes a Streamlit dashboard for local use and a FastAPI backend with WhatsApp automation through Twilio.

The project is designed for personal content workflows: configure your credentials, generate a post from a topic, optionally enrich it with current web context, and publish it to LinkedIn from either the Streamlit UI or WhatsApp.

## Features

- LinkedIn post generation with configurable tone, length, emoji usage, hashtags, and web search.
- LLM provider support for Google Gemini and OpenAI.
- Streamlit interface for local configuration and one-click posting.
- FastAPI backend for generation, posting, and WhatsApp webhook handling.
- Twilio WhatsApp flow for setup, draft generation, approval, rejection, and publishing.
- Tavily web search integration for recent source context when enabled.
- SQLite storage for WhatsApp user setup state and pending drafts.
- Environment-driven credentials with no API keys hardcoded in source code.

## Architecture

![AlaskaAI architecture diagram](static/architecture.png)

## Tech Stack

- Python
- Streamlit
- FastAPI
- LangChain
- Google Gemini through `langchain-google-genai`
- OpenAI through `langchain-openai`
- Tavily Search API
- Twilio WhatsApp API
- LinkedIn REST API
- SQLite

## Project Structure

```text
linkedin-agent/
|-- mcp_server/
|   |-- agents/
|   |   |-- post_writer_agent.py
|   |   |-- whatsapp_orchestrator.py
|   |-- llm/
|   |   |-- llm_config.py
|   |-- tools/
|   |   |-- linkedin_poster.py
|   |-- agent_runner.py
|   |-- context.py
|   |-- main.py
|   |-- whatsapp_sender.py
|   |-- whatsapp_store.py
|-- static/
|   |-- architecture.png
|   |-- streamlit-ui-1.png
|   |-- streamlit-ui-2.png
|-- streamlit/
|   |-- app.py
|-- requirements.txt
|-- README.md
```

## Setup

### 1. Clone the repository

```bash
git clone https://github.com/<your-username>/<your-repo>.git
cd linkedin-agent
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

Windows:

```bash
venv\Scripts\activate
```

macOS or Linux:

```bash
source venv/bin/activate
```

### 3. Install dependencies

```bash
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the project root. Do not commit this file.

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_gemini_api_key
OPENAI_API_KEY=your_openai_api_key
GEMINI_MODEL=gemini-3.1-flash-lite
OPENAI_MODEL=gpt-4o

TAVILY_API_KEY=your_tavily_api_key

LINKEDIN_ACCESS_TOKEN=your_linkedin_member_access_token
LINKEDIN_URN=urn:li:person:your_linkedin_person_id
LINKEDIN_PROFILE_URL=https://www.linkedin.com/in/your-profile/

TWILIO_ACCOUNT_SID=your_twilio_account_sid
TWILIO_AUTH_TOKEN=your_twilio_auth_token
TWILIO_WHATSAPP_FROM=whatsapp:+14155238886
```

Only one LLM key is required. If `LLM_PROVIDER` is omitted, the backend chooses OpenAI when `OPENAI_API_KEY` is present, otherwise Gemini when `GEMINI_API_KEY` is present.

`TAVILY_API_KEY` is only required when web search is enabled.

Twilio variables are only required for live WhatsApp replies. The local WhatsApp test endpoint works without Twilio credentials.

## Running the Application

### Start the FastAPI backend

```bash
uvicorn mcp_server.main:app --host 0.0.0.0 --port 8000 --reload
```

Backend documentation is available at:

```text
http://localhost:8000/docs
```

### Start the Streamlit frontend

Open a second terminal with the same virtual environment activated.

```bash
streamlit run streamlit/app.py
```

The Streamlit app opens at:

```text
http://localhost:8501
```

## Streamlit Workflow

The Streamlit app is the local dashboard for configuring and publishing posts.

1. Choose the LLM provider: `gemini` or `openai`.
2. Enter the required LLM key and LinkedIn credentials in the sidebar.
3. Optionally enter a Tavily key if you want web search.
4. Save settings. The app writes values to the local `.env` file.
5. Enter a LinkedIn post idea.
6. Select tone, length, emoji style, hashtag preference, and web search preference.
7. Click `Generate and Post to LinkedIn`.

The frontend calls the FastAPI `/generate_and_post` endpoint. The backend generates the final post, publishes it through LinkedIn, and returns the configured profile URL or LinkedIn feed fallback.

## WhatsApp Integration

WhatsApp support is implemented with Twilio WhatsApp webhooks and the FastAPI backend.

### WhatsApp flow

1. The user sends `setup` to the connected WhatsApp number.
2. The agent asks for Gemini API key, Tavily API key, LinkedIn access token, and LinkedIn URN.
3. Setup data is stored locally in `whatsapp_agent.db`.
4. The user sends a request such as:

```text
send post about AI agents in enterprise automation
```

5. The agent asks for post style options.
6. The backend generates a draft and sends it back on WhatsApp.
7. The user replies `accept` to publish or `reject` to discard.
8. Accepted drafts are published to LinkedIn through the configured LinkedIn credentials.

### Local WhatsApp testing

You can test the WhatsApp orchestrator without Twilio:

```bash
curl -X POST http://localhost:8000/whatsapp/local_test \
  -H "Content-Type: application/json" \
  -d "{\"from\":\"whatsapp:+12223334444\",\"message\":\"status\"}"
```

### Twilio webhook setup

1. Start the FastAPI backend locally.
2. Expose it through a public HTTPS tunnel such as ngrok.
3. In Twilio, configure the WhatsApp sandbox or sender webhook to:

```text
https://your-public-url/whatsapp/webhook
```

4. Set the HTTP method to `POST`.
5. Configure `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, and `TWILIO_WHATSAPP_FROM` in `.env`.

The webhook accepts Twilio form fields such as `From`, `To`, and `Body`, then returns TwiML. Long replies are split and sent in parts to stay within comfortable WhatsApp message limits.

## LinkedIn Integration

The app publishes through LinkedIn's REST posts endpoint.

Required LinkedIn values:

- `LINKEDIN_ACCESS_TOKEN`: A valid LinkedIn member access token with posting permission.
- `LINKEDIN_URN`: The author URN, usually in the format `urn:li:person:<id>`.
- `LINKEDIN_PROFILE_URL`: Optional profile URL used in success messages.

The backend normalizes plain person IDs into `urn:li:person:<id>` before publishing.

## API Endpoints

### `POST /generate_and_post`

Generates a LinkedIn post and publishes it immediately.

Request body:

```json
{
  "user_prompt": "Write about agent orchestration in enterprise AI",
  "tone": "Professional",
  "post_length": "Medium",
  "emoji_style": "Standard",
  "include_hashtags": "Yes",
  "web_search": false
}
```

### `POST /whatsapp/local_test`

Runs the WhatsApp agent locally with a JSON payload.

### `POST /whatsapp/webhook`

Receives Twilio WhatsApp webhook events and returns TwiML.

## License

This project is licensed under the MIT License - see the LICENSE file for details.
