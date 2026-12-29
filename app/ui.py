"""The web page. It only talks to the API and makes no decisions of its own.

Run:  python -m app.ui
"""

import gradio as gr
import httpx

from app import config

API = f"http://{config.API_HOST}:{config.API_PORT}"
NOTE = "Answers come only from documents that your role may read."


def call_api(path: str, body: dict | None, token: str = "") -> tuple[int, dict]:
    """Send a request to the API. Returns the status code and the reply."""
    headers = {"Authorization": f"Bearer {token}"} if token else {}
    try:
        method = "GET" if body is None else "POST"
        reply = httpx.request(method, API + path, json=body, headers=headers, timeout=config.MODEL_TIMEOUT + 10)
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


def rating(visible: bool, message: str = ""):
    """Show or hide the thumbs, and the message next to them."""
    return gr.update(visible=visible), message


def rate(helpful: bool, answer_id: str, token: str):
    status, reply = call_api("/feedback", {"answer_id": answer_id, "helpful": helpful}, token)
    return rating(False, "Saved on this computer." if status == 200 else reply["detail"])


def ask(question: str, token: str):
    status, reply = call_api("/ask", {"question": question or ""}, token)
    if status == 401:  # the login has expired
        return "", "", "", reply["detail"], "", *rating(False), *show_pages(False)
    if status != 200:
        return reply["detail"], "", token, "", "", *rating(False), *show_pages(True)
    sources = "\n".join(f"- **{source['doc_id']}** {source['title']}" for source in reply["sources"])
    details = f"**Sources**\n\n{sources or 'none'}\n\n"
    details += f"Model: {reply['model'] or 'not needed'}{' (saved answer)' if reply['cached'] else ''}"
    details += f" | Time: {reply['seconds']} s"
    return reply["answer"], details, token, "", reply["answer_id"], *rating(True), *show_pages(True)


def show_usage(token: str) -> str:
    status, usage = call_api("/usage", None, token)
    if status != 200:
        return usage["detail"]
    if not usage["questions"]:
        return "No questions yet."
    rows = "\n".join(
        f"| {m['name']} | {m['questions']} | {m['questions'] / usage['questions']:.0%} | {m['median_seconds']} s |"
        for m in usage["models"]
    )
    return (
        f"**{usage['questions']}** questions | **{usage['cache_hits']}** saved answers used | "
        f"**{usage['fallbacks']}** times the second model had to help\n\n"
        f"Estimated cost: **${usage['estimated_cost']:.6f}** on a paid plan. This demo uses a free plan and pays nothing.\n\n"
        f"| Answered by | Questions | Share | Median time |\n|---|---|---|---|\n{rows}\n\n"
        f"Prices: {usage['price_source']}"
    )


def log_out():
    return "", "", "", "", "", "", "", *rating(False), *show_pages(False)


with gr.Blocks(title="Enterprise Knowledge Assistant") as page:
    token = gr.State("")
    answer_id = gr.State("")
    gr.Markdown("# Marsevane knowledge assistant\nA demo with a fictional company. The login is for show only.")

    with gr.Column(visible=True) as login_page:
        username = gr.Textbox(label="User name", placeholder="hr, it, support or finance")
        password = gr.Textbox(label="Password", type="password")
        login_button = gr.Button("Log in", variant="primary")
        login_message = gr.Markdown()

    with gr.Column(visible=False) as ask_page:
        gr.Markdown(NOTE)
        who = gr.Markdown()
        question = gr.Textbox(label="Your question", placeholder="How many days of annual leave do I get?")
        ask_button = gr.Button("Ask", variant="primary")
        answer = gr.Textbox(label="Answer", interactive=False, lines=3)
        details = gr.Markdown()
        with gr.Row(visible=False) as thumbs:
            up_button = gr.Button("\U0001f44d Helpful", size="sm")
            down_button = gr.Button("\U0001f44e Not helpful", size="sm")
        rating_message = gr.Markdown()
        with gr.Accordion("Usage", open=False):
            usage_button = gr.Button("Show usage", size="sm")
            usage = gr.Markdown()
        logout_button = gr.Button("Log out", size="sm")

    pages = [login_page, ask_page]
    gr.on(
        [login_button.click, password.submit],
        log_in, [username, password], [token, login_message, who, *pages],
    ).then(lambda: "", None, password)  # fmt: skip
    gr.on(
        [ask_button.click, question.submit],
        ask, [question, token], [answer, details, token, login_message, answer_id, thumbs, rating_message, *pages],
    )  # fmt: skip
    up_button.click(lambda *sent: rate(True, *sent), [answer_id, token], [thumbs, rating_message], api_name="rate_up")
    down_button.click(lambda *sent: rate(False, *sent), [answer_id, token], [thumbs, rating_message], api_name="rate_down")
    usage_button.click(show_usage, token, usage)
    logout_button.click(log_out, None, [token, question, answer, details, usage, login_message, answer_id, thumbs, rating_message, *pages])


if __name__ == "__main__":
    page.launch(server_name=config.API_HOST, server_port=config.UI_PORT)
