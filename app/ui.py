"""The web page. It only talks to the API and makes no decisions of its own.

Run:  python -m app.ui
"""

import gradio as gr
import httpx

from app import config

API = f"http://{config.API_HOST}:{config.API_PORT}"
WARNING = "**Not yet secured:** every user can currently see answers from every document."


def call_api(path: str, body: dict, token: str = "") -> tuple[int, dict]:
    """Send a request to the API. Returns the status code and the reply."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        reply = httpx.post(API + path, json=body, headers=headers, timeout=config.MODEL_TIMEOUT + 10)
        return reply.status_code, reply.json()
    except (httpx.HTTPError, ValueError):
        return 0, {"detail": "The assistant is not running. Start it with .\\start.ps1"}


def show_pages(logged_in: bool):
    """Show the question page or the login page."""
    return gr.update(visible=not logged_in), gr.update(visible=logged_in)


def log_in(username: str, password: str):
    status, reply = call_api("/login", {"username": username or "", "password": password or ""})
    if status != 200:
        return "", reply["detail"], "", *show_pages(False)
    return reply["token"], "", f"Logged in as **{reply['role']}**", *show_pages(True)


def ask(question: str, token: str):
    status, reply = call_api("/ask", {"question": question or ""}, token)
    if status == 401:  # the login has expired
        return "", "", "", reply["detail"], *show_pages(False)
    if status != 200:
        return reply["detail"], "", token, "", *show_pages(True)
    sources = "\n".join(f"- **{source['doc_id']}** {source['title']}" for source in reply["sources"])
    details = f"**Sources**\n\n{sources or 'none'}\n\n"
    details += f"Model: {reply['model'] or 'not needed'} | Time: {reply['seconds']} s"
    return reply["answer"], details, token, "", *show_pages(True)


def log_out():
    return "", "", "", "", "", *show_pages(False)


with gr.Blocks(title="Enterprise Knowledge Assistant") as page:
    token = gr.State("")
    gr.Markdown("# Marsevane knowledge assistant\nA demo with a fictional company. The login is for show only.")

    with gr.Column(visible=True) as login_page:
        username = gr.Textbox(label="User name", placeholder="hr, it, support or finance")
        password = gr.Textbox(label="Password", type="password")
        login_button = gr.Button("Log in", variant="primary")
        login_message = gr.Markdown()

    with gr.Column(visible=False) as ask_page:
        gr.Markdown(WARNING)
        who = gr.Markdown()
        question = gr.Textbox(label="Your question", placeholder="How many days of annual leave do I get?")
        ask_button = gr.Button("Ask", variant="primary")
        answer = gr.Textbox(label="Answer", interactive=False, lines=3)
        details = gr.Markdown()
        logout_button = gr.Button("Log out", size="sm")

    pages = [login_page, ask_page]
    gr.on(
        [login_button.click, password.submit],
        log_in, [username, password], [token, login_message, who, *pages],
    ).then(lambda: "", None, password)  # fmt: skip
    gr.on(
        [ask_button.click, question.submit],
        ask, [question, token], [answer, details, token, login_message, *pages],
    )  # fmt: skip
    logout_button.click(log_out, None, [token, question, answer, details, login_message, *pages])


if __name__ == "__main__":
    page.launch(server_name=config.API_HOST, server_port=config.UI_PORT)
