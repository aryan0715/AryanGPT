import base64
import os
import tempfile
import uuid

import pytest
from fastapi.testclient import TestClient

tmp = tempfile.TemporaryDirectory()
os.environ["ARYAN_DATA"] = tmp.name
from backend.app import app
from backend.engine import DATA, GPT, ROOT, SMALL, Job, intent, messages, select

client = TestClient(app, headers={"x-aryan": "1"})
chat = str(uuid.uuid4())


def job(prompt="hello", **kw):
    return Job(chat=chat, prompt=prompt, **kw)


@pytest.mark.parametrize(
    "prompt,route",
    [
        ("Generate an image of a bird", "zimage"),
        ("write Python code to generate an image", "text"),
        ("Draw an owl", "zimage"),
        ("Explain 2+2", "text"),
    ],
)
def test_router(prompt, route):
    assert intent(job(prompt)) == route


def test_pressure():
    assert select(job(), 13, [GPT, SMALL]) == GPT
    assert select(job(), 5, [GPT, SMALL]) == SMALL
    with pytest.raises(ValueError):
        select(job(model="gpt"), 3, [GPT])
    with pytest.raises(ValueError):
        select(job(model="flux"), 2, [])


def test_local():
    assert (
        client.post(
            "/api/chat", json={}, headers={"origin": "https://example.com"}
        ).status_code
        == 403
    )
    assert (
        client.post(
            "/api/chat", json={"chat": chat, "prompt": "x", "file": "../../etc"}
        ).status_code
        == 422
    )
    assert (
        client.post("/api/chat", json=job(retry=True).model_dump()).status_code == 409
    )
    assert client.get("/api/images/test.png").status_code == 404


def test_files():
    def upload(kind, data):
        return client.post(
            "/api/files", json=dict(kind=kind, payload=base64.b64encode(data).decode())
        )

    assert upload("image", b"invalid").status_code == 422
    assert upload("text", b"\0").status_code == 422
    key = upload("text", b"print(42)").json()
    assert "print(42)" in messages(job(file=key), [])[-1]["content"]
    with pytest.raises(ValueError):
        messages(job("x" * 5000, context=2048), [])


def test_mini():
    path = ROOT / "data/mini_gpt.pt"
    if not path.exists():
        pytest.skip("User checkpoint not installed")
    (DATA / path.name).symlink_to(path)
    for retry in (False, True):
        response = client.post(
            "/api/chat", json=job("Romeo", model="mini", retry=retry).model_dump()
        )
        assert '"done": true' in response.text, response.text[-400:]
    rows = client.get("/api/chats/" + chat).json()
    assert len(rows) == 1 and len(rows[0]["answer"]) == 300
    assert client.delete("/api/chats/" + chat).json()["deleted"] == 1
    assert not client.get("/api/chats").json()


def test_history_keeps_attachment():
    key = "f" * 32 + ".txt"
    (DATA / key).write_text("source text")
    row = dict(prompt="Explain", answer="ok", file=key, image=None)
    turns = messages(job(), [row])
    assert "source text" in turns[1]["content"]
    assert turns[-1]["content"] == "hello"
    assert len(messages(job(), [{**row, "answer": "x" * 20000}])) == 2


def test_uploaded_image():
    import io

    from PIL import Image

    raw = io.BytesIO()
    Image.new("RGB", (1200, 600), "blue").save(raw, "JPEG")
    key = client.post(
        "/api/files",
        json={"kind": "image", "payload": base64.b64encode(raw.getvalue()).decode()},
    ).json()
    assert intent(job("Make it red", file=key)) == "flux"
    data = client.get("/api/images/" + key)
    assert Image.open(io.BytesIO(data.content)).size == (1024, 512)
    assert data.headers["content-type"] == "image/png"


def test_manual_and_auto():
    assert intent(job("Draw a diagram", model="small")) == "small"
    assert intent(job("/image a python in the rainforest")) == "zimage"
    assert select(job(), 14, [SMALL]) == SMALL
    with pytest.raises(ValueError):
        select(job(), 10, [])


def test_specialized_fallbacks():
    from backend.engine import GENERAL

    models = [GPT, GENERAL, SMALL]
    assert select(job("Write C++ code"), 4, models) == SMALL
    assert select(job("What is 18 times 12?"), 4, models) == GENERAL
    assert select(job("Write Python", model="general"), 4, models) == GENERAL


def test_history_title_and_deletion():
    from backend.app import sql

    key = str(uuid.uuid4())
    for prompt in ("Original title", "Follow up"):
        sql("INSERT INTO turns(chat,prompt,answer) VALUES(?,?,?)", key, prompt, "")
    assert (
        next(row for row in client.get("/api/chats").json() if row["chat"] == key)[
            "title"
        ]
        == "Original title"
    )
    assert client.delete("/api/chats/" + key).json() == {"deleted": 2}


def test_invalid_settings():
    for overrides in [
        {"context": 100000},
        {"size": 4096},
        {"model": "remote"},
        {"prompt": "   "},
        {"effort": "max"},
    ]:
        payload = job().model_dump() | overrides
        assert client.post("/api/chat", json=payload).status_code == 422


def test_mapped_gpt_headroom():
    assert select(job(context=2048), 8.1, [GPT, SMALL]) == GPT
    assert select(job(context=8192), 8.1, [GPT, SMALL]) == SMALL
    assert select(job(context=2048, model="gpt"), 7.1, [GPT]) == GPT
    with pytest.raises(ValueError):
        select(job(model="gpt", context=4096), 7.1, [GPT])
